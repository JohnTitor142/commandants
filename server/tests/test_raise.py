"""Relève des morts (17/12/2026) : les nécromanciens relèvent les soldats morts-vivants tombés près d'eux."""
import numpy as np
import pytest

from app import sim

DT = 1.0 / sim.TICK_RATE


@pytest.fixture
def world():
    """Commandant 0 en Légions des morts, sans horde (rien ne tue à part le test)."""
    return sim.World(sim.Settings(monsters=0, factions=("undead",) + ("royaume",) * (sim.OWNERS - 1)))


def _reg(w, kind):
    r = np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == 0) & (w.reg_state == sim.REG_LINE))
    assert len(r), f"pas de régiment {kind} en ligne"
    return int(r[0])


def _kill(w, r, n, at):
    """Tue n soldats du régiment r, posés en `at`, et renvoie leurs numéros."""
    ids = np.flatnonzero(w.alive & (w.reg == r))[:n]
    w.x[ids], w.y[ids] = at
    w.hp[ids] = 0.0
    return ids


def _necro_at(w):
    n = _reg(w, sim.NECROMANCER)
    return (float(w.reg_cx[n]), float(w.reg_cy[n]))


def test_soldiers_fallen_near_necromancers_rise_in_their_regiment(world):
    w = world
    sk = _reg(w, sim.SKELETON)
    w.step(DT)
    full = int(w.reg_alive[sk])
    at = _necro_at(w)
    _kill(w, sk, 2, at)
    w.step(DT)
    assert int(w.reg_alive[sk]) == full                      # tombés puis relevés dans le même pas
    back = np.flatnonzero(w.alive & (w.reg == sk) & (np.hypot(w.x - at[0], w.y - at[1]) < 30))
    assert len(back) >= 2
    assert np.allclose(w.hp[back[:2]], w.ks[sim.SKELETON, sim.HP] * sim.RAISE_HP)
    raised = [f for f in w.fx_out if f["t"] == "raise"]
    assert raised and len(raised[0]["pts"]) == 2


def test_at_most_raise_n_per_necromancer_regiment_then_cooldown(world):
    w = world
    w.raise_cd[:] = 0.0
    necro = np.flatnonzero((w.reg_kind == sim.NECROMANCER) & (w.reg_owner == 0))
    for n in necro[1:]:                                      # un seul régiment de nécromanciens
        w.reg_state[n] = sim.REG_ROUT
    sk = _reg(w, sim.SKELETON)
    w.step(DT)
    full = int(w.reg_alive[sk])
    _kill(w, sk, sim.RAISE_N + 4, _necro_at(w))
    w.step(DT)
    assert int(w.reg_alive[sk]) == full - 4
    assert len(w.corpses) == 4
    for _ in range(int(sim.RAISE_EVERY * sim.TICK_RATE) + 1):
        w.step(DT)
    assert int(w.reg_alive[sk]) == full - 4 + sim.RAISE_N    # une seconde relève après la recharge


def test_corpses_far_from_necromancers_rot(world):
    w = world
    sk = _reg(w, sim.SKELETON)
    w.step(DT)
    full = int(w.reg_alive[sk])
    nx, ny = _necro_at(w)
    _kill(w, sk, 3, (nx, ny + sim.RAISE_R + 200))
    w.step(DT)
    assert len(w.corpses) == 3 and int(w.reg_alive[sk]) == full - 3
    for _ in range(int(sim.CORPSE_TTL * sim.TICK_RATE) + 1):
        w.step(DT)
    assert len(w.corpses) == 0                               # trop tard : le cadavre ne se relève plus


def test_only_undead_rank_and_file_leave_corpses(world):
    w = world
    necro = _reg(w, sim.NECROMANCER)
    _kill(w, necro, 2, _necro_at(w))                         # les nécromanciens eux-mêmes ne se relèvent pas
    w.step(DT)
    assert len(w.corpses) == 0
    other = int(np.flatnonzero((w.reg_owner == 1) & (w.reg_state == sim.REG_LINE))[0])
    _kill(w, other, 2, _necro_at(w))                         # ni les soldats des autres factions
    w.step(DT)
    assert len(w.corpses) == 0


def test_freed_regiment_forgets_its_corpses(world):
    w = world
    sk = _reg(w, sim.SKELETON)
    nx, ny = _necro_at(w)
    _kill(w, sk, 2, (nx, ny + sim.RAISE_R + 200))
    w.step(DT)
    assert len(w.corpses) == 2
    w._free_regiment(sk)
    assert len(w.corpses) == 0
