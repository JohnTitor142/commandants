"""Entraide des IA (content/aihelp.py) : une IA tranquille prête des régiments au secteur qui plie, et les reprend."""
from __future__ import annotations

import numpy as np

from app.content.aihelp import CALL_TIME, EVERY, LEND, LEND_KEEP, STAY
from app.sim import GOBLIN, OWNERS, PHASE_WAVE, REG_LINE, Settings, World

DT = 0.05


def world() -> World:
    w = World(Settings(monsters=0, waves=20, map="grand-carrefour", ai_help=True, monster_hp=4.0))
    w.phase, w.wave, w.wave_left = PHASE_WAVE, 3, 0
    w.wave_queue = []
    return w


def horde(w: World, owner: int, n: int = 400, rad: float = 1700.0) -> None:
    """n gobelins dans le secteur d'un commandant."""
    ang = w.map.angle((owner + 0.5) / OWNERS)
    for i in range(n):
        x, y = w.map.at(ang, rad + 12 * (i % 20))
        w._spawn(1, GOBLIN, x + 14 * (i // 20 - 10) * -np.sin(ang), y + 14 * (i // 20 - 10) * np.cos(ang))


def lent(w: World, to: int) -> np.ndarray:
    return np.flatnonzero(w.support.to == to)


def test_calm_ais_reinforce_the_sector_under_attack():
    w = world()
    horde(w, 0)
    w.support.update(EVERY * DT)
    assert w.support.need[0] > 25 and w.support.need[1:].max() < 1
    sent = lent(w, 0)
    by = np.bincount(w.reg_owner[sent], minlength=OWNERS)
    assert by[0] == 0 and (by[1:] > 0).all() and by.max() <= LEND
    for o in range(1, OWNERS):                               # elle garde toujours de quoi tenir chez elle
        assert ((w.reg_owner == o) & (w.reg_state == REG_LINE) & ~w.reg_hero & (w.support.to < 0)).sum() >= LEND_KEEP
    # postes dans le secteur aidé, jamais deux régiments au même endroit
    assert (w.support.sector(w.reg_tx[sent], w.reg_ty[sent]) == 0).mean() > 0.6
    spots = np.stack([w.reg_tx[sent], w.reg_ty[sent]], axis=1)
    gaps = np.hypot(*(spots[:, None] - spots[None]).transpose(2, 0, 1)) + 1e9 * np.eye(len(sent))
    assert gaps.min() > 90


def test_reinforcements_go_home_when_it_is_over():
    w = world()
    horde(w, 0)
    w.support.update(EVERY * DT)
    sent = lent(w, 0)
    w._update_ai()
    assert (w.support.to[sent] == 0).all()                   # l'IA ne les rappelle pas tant que ça dure
    w.alive[w.team == 1] = False
    w.support.update(1.0)
    assert len(lent(w, 0))                                   # pas d'aller-retour : ils restent un moment
    w.support.since[:] = STAY + 1
    w.support.update(1.0)
    assert not len(lent(w, 0))
    w.reg_cx[sent], w.reg_cy[sent], w.reg_moving[sent] = w.reg_tx[sent], w.reg_ty[sent], False      # arrivés au front
    w._update_ai()
    assert np.allclose(w.reg_tx[sent], w.home_x[sent], atol=3) and np.allclose(w.reg_ty[sent], w.home_y[sent], atol=3)


def test_an_attacked_ai_lends_nothing_and_a_player_is_never_ordered_around():
    w = world()
    w.humans[2] = "Alice"
    horde(w, 0)
    horde(w, 1)
    w.support.update(EVERY * DT)
    by = np.bincount(w.reg_owner[w.support.to >= 0], minlength=OWNERS)
    assert by[0] == by[1] == by[2] == 0 and by[3] > 0


def test_a_player_calls_for_help():
    w = world()
    w.humans[0] = "Alice"
    x, y = w.map.at(w.map.angle(0.5 / OWNERS), 1000.0)
    w.support.call(0, x, y)                                  # aucun danger mesuré : ils viennent quand même
    sent = lent(w, 0)
    assert len(sent) >= 3 and np.hypot(w.reg_tx[sent] - x, w.reg_ty[sent] - y).max() < 700
    said = [m["text"] for o, m in w.private_out if o == 0]
    assert any("en renfort" in t for t in said)
    n = w.support.sent
    w.support.call(0, x + 50, y)                             # deuxième ping : pas une armée de plus
    assert w.support.sent == n
    w.support.since[:] = STAY + 1
    w.support.update(CALL_TIME + 1)
    assert not len(lent(w, 0))


def test_nobody_can_come():
    w = world()
    w.humans[0] = "Alice"
    for o in range(1, OWNERS):
        horde(w, o)
    w.support.update(EVERY * DT)
    w.support.call(0, w.bx + 500, w.by)
    assert not len(lent(w, 0))
    assert any("Aucun allié" in m["text"] for o, m in w.private_out if o == 0)
