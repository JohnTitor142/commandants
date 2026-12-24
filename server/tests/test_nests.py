"""Nids de monstres (content/nests.py) : naissance, garde, couvée, éclosion, butin, ordre d'attaque."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.content import nests as nst
from app.content.daytime import NIGHT_GOLD, NIGHT_SPEED
from app.content.maps import catalog
from app.sim import ARCHER, NEST, SWORD, Settings, World
from tests.test_sim import DT


def _world(map_id="grand-carrefour", **kw):
    w = World(Settings(monsters=4000, waves=20, map=map_id, nests=True, **kw))
    w.humans[0] = "J"
    return w


def _end_wave(w, wave):
    w.alive[w._horde()] = False
    w.wave, w.phase, w.wave_left, w.wave_queue, w.tick = wave, sim.PHASE_WAVE, 0, [], 0
    for n in w.nests.list:
        n.out = []
    w._update_waves(DT, 0)
    assert w.phase == sim.PHASE_PAUSE


def _start_wave(w):
    w.timer = 0.0
    w.aug.settle(force=True)
    w._update_waves(DT, 0)
    assert w.phase == sim.PHASE_WAVE


def _regs(w, kind, owner=0):
    return np.flatnonzero((w.reg_owner == owner) & (w.reg_kind == kind) & (w.reg_state == sim.REG_LINE)).tolist()


def _teleport(w, r, x, y, face=0.0):
    men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
    w.x[men] += x - w.reg_cx[r]
    w.y[men] += y - w.reg_cy[r]
    w.reg_cx[r] = w.reg_tx[r] = x
    w.reg_cy[r] = w.reg_ty[r] = y
    w.reg_face[r] = w.reg_tface[r] = face
    w.reg_moving[r] = False


def test_shared_constants():
    assert (nst.CELL, nst.REG_ROUT) == (sim.CELL, sim.REG_ROUT)


def test_every_map_has_room_for_a_nest():
    for m in catalog():
        w = _world(m["id"])
        s = w.nests.sites()
        assert len(s) >= 5, m["id"]
        d = np.hypot(s[:, 0] - w.bx, s[:, 1] - w.by)
        assert d.min() >= nst.NEAR[0] and d.max() <= nst.NEAR[1] + nst.FAR


def test_calendar():
    w = _world()
    seen = {}
    for wave in range(1, 9):
        _end_wave(w, wave)
        seen[wave] = [(n["stage"], n["hatch"]) for n in w.nests.state()]
        _start_wave(w)
    assert seen[1] == [] and seen[2] == [(1, 6)] * 2 and seen[3] == [(2, 6)] * 2             # par deux...
    assert seen[4] == [(3, 6)] * 2 + [(1, 8)] * 2 and seen[5] == [(3, 6)] * 2 + [(2, 8)] * 2
    assert seen[6] == [(3, 8)] * 2 + [(1, 10)] * 2
    assert seen[8] == [(3, 10)] * 2 + [(1, 12)] * 3                                          # ... puis par trois
    assert max(map(len, seen.values())) <= nst.NEST_MAX
    w = World(Settings(waves=20, map="grand-carrefour", nests=False))
    _end_wave(w, 2)
    assert not w.nests.list


def test_a_nest_neither_moves_nor_holds_the_wave_back():
    w = _world()
    _end_wave(w, 2)
    n = w.nests.list[0]
    men = w.nests.guard[w.alive] == n.id
    assert men.sum() == 1 + nst.GUARDS + 2 * nst.GUARDS_WAVE and not w._horde().any()
    for _ in range(60):
        w.step(DT)
    assert (w.x[n.unit], w.y[n.unit]) == (n.x, n.y)
    g = np.flatnonzero(w.alive & (w.nests.guard == n.id))
    assert np.hypot(w.x[g] - n.x, w.y[g] - n.y).max() < nst.GUARD_RING[1] + 40          # les gardes restent là
    assert w.game_state()["nests"][0]["hp"] == 100
    _end_wave(w, 3)                                                                    # la vague finit, nid debout
    assert n in w.nests.list


def test_brood_is_announced_then_released_and_lost_with_the_nest():
    w = _world()
    _end_wave(w, 2)
    n, other = w.nests.list
    w.alive[(w.nests.guard == other.id)] = False         # un seul nid, sans butin pour l'autre
    w.nests._gone(other)
    w._draw_roster(3)
    k = w.nests.brood(n, 3)
    assert k == round(w.wave_size(3) * nst.BROOD[0]) and w.nests.state()[0]["brood"] == k
    total = w.game_state()["next"][1]
    _start_wave(w)
    assert w.nests.pending() == k and w.game_state()["left"] == total
    before = w.nests.pending()
    for _ in range(int(nst.BROOD_EVERY / DT) + 2):
        w.nests.step(DT)
    assert w.nests.pending() == before - n.pack
    gold, xp = w.gold.copy(), w.heroes[2].xp
    w.alive[n.unit] = False
    w.nests.step(DT)
    assert not w.nests.list and w.nests.pending() == 0 and w.nests.razed == 1
    np.testing.assert_allclose(w.gold - gold, nst.LOOT + 2 * nst.LOOT_WAVE)             # tous, ceux de la ligne aussi
    assert w.heroes[2].xp > xp
    assert (w.nests.guard < 0).all() and w._horde().sum() > 0                          # les gardes rejoignent la horde
    assert [m["stage"] for m in w.fx_out if m["t"] == "nest"] == ["born", "born", "razed"]


def test_an_old_nest_hatches_into_a_queen():
    w = _world()
    for wave in (2, 3, 4, 5):
        _end_wave(w, wave)
        _start_wave(w)
    assert [n.born for n in w.nests.list] == [4, 4]
    q = np.flatnonzero(w.alive & (w.kind == nst.QUEEN))
    assert len(q) == 2 and w._horde()[q[0]] and sim.IS_BOSS[nst.QUEEN]
    d0 = w.qg_dist[int(w.x[q[0]] // 32), int(w.y[q[0]] // 32)]
    for _ in range(100):
        w.step(DT)
    assert w.qg_dist[int(w.x[q[0]] // 32), int(w.y[q[0]] // 32)] < d0                  # elle marche sur le QG


def test_raid_order_and_razing():
    w = _world()
    w.s.waves = 0                                                                     # personne d'autre sur la carte
    w.s.monsters = 0
    n = w.nests.born(2)
    regs = [_regs(w, SWORD)[0], _regs(w, ARCHER)[0]]
    for i, r in enumerate(regs):
        _teleport(w, r, n.x + 300, n.y - 60 + 120 * i, np.pi)
    assert w.order_raid(0, regs, 999) == [] and w.order_raid(1, regs, n.id) == []
    assert w.order_raid(0, regs, n.id) == regs
    d = [np.hypot(w.reg_tx[r] - n.x, w.reg_ty[r] - n.y) for r in regs]
    assert d[0] < nst.NEST_BODY + 10 and 100 < d[1] <= 200
    w.hp[w.team == 0] = 1e6
    w.reg_morale[:] = 100
    for _ in range(int(60 / DT)):
        w.step(DT)
        w.reg_morale[:] = 100
        if not w.nests.list:
            break
    assert not w.nests.list, w.hp[n.unit]


def test_guards_come_out_against_a_distant_shooter():
    w = _world()
    w.s.waves = 0
    w.s.monsters = 0
    n = w.nests.born(2)
    r = _regs(w, ARCHER)[0]
    _teleport(w, r, n.x + 700, n.y)
    g = np.flatnonzero(w.alive & (w.nests.guard == n.id) & (w.kind != NEST))
    x0 = w.x[g].mean()
    for _ in range(40):
        w.step(DT)
    assert abs(w.x[g].mean() - x0) < 20
    for _ in range(40):
        w.hp[n.unit] -= 1
        w.step(DT)
    assert w.x[g].mean() > x0 + 60


@pytest.mark.parametrize("how", ["knock", "vampire", "strongest"])
def test_a_nest_is_not_an_ordinary_monster(how):
    w = _world()
    n = w.nests.born(2)
    u = np.array([n.unit])
    if how == "knock":
        w.knock_units(n.x - 10, n.y, u, 100)
        assert w.kb_t[n.unit] == 0
    elif how == "vampire":
        w.raise_vampires(0, u, 5)
        w._birth_vampires()
        assert not (w.team[w.alive] == sim.VAMPIRE).any()
    else:
        assert w.strongest_monster(n.x, n.y, 30) != n.unit


def _lone_orc(w, x, y):
    u = w._spawn(1, sim.ORC, x, y)
    w.hp[u] = 1e6
    return u


def test_corruption_spreads_slowly_then_withdraws():
    w = _world()
    w.s.waves = w.s.monsters = 0
    n = w.nests.born(2)
    c = w.nests.creep[0]
    assert w.nests.creep_state() == [[n.id, round(n.x), round(n.y), nst.CREEP_START]]
    for _ in range(int(60 / DT)):
        w.nests.step(DT)
    assert c.r == pytest.approx(nst.CREEP_START + 60 * nst.CREEP_GROW, rel=0.01)
    for _ in range(int(900 / DT)):
        w.nests.step(DT)
    assert c.r == nst.CREEP_MAX
    w.alive[n.unit] = False
    w.nests.step(DT)
    w.nests.step(DT)
    assert not w.nests.list and 0 < c.r < nst.CREEP_MAX
    for _ in range(int(nst.CREEP_MAX / nst.CREEP_FADE / DT) + 2):
        w.nests.step(DT)
    assert w.game_state()["creep"] == []


def test_monsters_run_on_corruption_and_at_night():
    w = _world()
    w.alive[w.team == 0] = False
    x, y = w.bx + 700.0, w.by
    u = _lone_orc(w, x, y)

    def pace(creep, day):
        w.nests.creep = [nst.Creep(1, x, y, 400.0)] if creep else []
        w.day_t = day
        w.x[u], w.y[u] = x, y
        w._update_day = w._update_waves = lambda *a: None
        w.step(DT)
        return float(np.hypot(w.vx[u], w.vy[u]))

    base = pace(False, 0.1)
    assert base > 0
    assert pace(True, 0.1) == pytest.approx(base * nst.CREEP_SPEED, rel=0.02)
    assert pace(False, 0.6) == pytest.approx(base * NIGHT_SPEED, rel=0.02)
    assert w.night and w.night_gold == NIGHT_GOLD
    fly = w.nests.pace(np.array([x]), np.array([y]), np.array([True]))
    assert np.all(fly == 1.0)


def test_night_kills_pay_more():
    w = _world()
    earned = []
    for day in (0.1, 0.6):
        w._update_day = lambda *a: None
        w.day_t = day
        before = w.gold.copy()
        u = _lone_orc(w, w.bx + 900, w.by)
        w.hit_units(0, np.array([u]), 1e9)
        w.step(DT)
        assert not w.alive[u]
        earned.append((w.gold - before)[0])
    assert earned[1] - earned[0] == pytest.approx(5 * (NIGHT_GOLD - 1), rel=0.05)
