"""Côté attaqué en priorité par chaque vague et revenu de base (17/12/2026)."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.sim import PHASE_PAUSE, PHASE_WAVE, TICK_RATE, WAVE_FOCUS, Settings, World

DT = 1 / TICK_RATE


def test_each_wave_has_a_main_side_announced_during_the_pause():
    w = World(Settings(monsters=0))
    assert w.phase == PHASE_PAUSE and 0 <= w.next_focus < len(w.map.spawns)
    f = w.game_state()["focus"]
    assert f["spawn"] == w.next_focus and f["dir"].startswith(("l'", "le "))
    assert (f["x"], f["y"]) == tuple(w.map.spawns[w.next_focus][:2])
    announced = w.next_focus
    w.timer = 0.0
    w.step(DT)
    assert w.phase == PHASE_WAVE and w.focus == announced          # la vague attaque bien le côté annoncé
    assert w.game_state()["focus"]["spawn"] == announced


def test_never_the_same_side_twice_in_a_row():
    w = World(Settings(monsters=0))
    for _ in range(60):
        w.focus = w.next_focus
        w._pick_focus()
        assert w.next_focus != w.focus and 0 <= w.next_focus < len(w.map.spawns)


def test_most_bursts_come_from_the_main_side():
    w = World(Settings(monsters=0))
    w.focus = 1
    sy = np.array([s[1] for s in w.map.spawns])                    # carte classique : 3 arrivées l'une sous l'autre
    hits = np.zeros(len(sy))
    for _ in range(300):
        w._spawn_monsters(1)
        i = int(np.flatnonzero(w.alive & (w.team == 1))[-1])
        hits[np.argmin(np.abs(sy - w.y[i]))] += 1
        w.alive[i] = False
    share = hits[1] / hits.sum()
    expected = WAVE_FOCUS + (1 - WAVE_FOCUS) / len(sy)               # 65 % d'office + sa part du reste
    assert share == pytest.approx(expected, abs=0.08)


def test_endless_horde_has_no_main_side():
    w = World(Settings(monsters=0, waves=0))
    assert w.focus == w.next_focus == -1 and w.game_state()["focus"] is None


def test_base_income_pays_every_commander_during_the_game(monkeypatch):
    monkeypatch.setattr(sim, "BASE_INCOME", 2.0)
    w = World(Settings(monsters=0))
    for o in range(4):
        w.claim_commander(f"j{o}")                                 # des joueurs : aucune IA ne dépense
    g0 = w.gold.copy()
    for _ in range(5 * TICK_RATE):
        w.step(DT)
    assert w.gold - g0 == pytest.approx(np.full(4, 10.0), abs=0.01)
    lobby = World(Settings(monsters=0, lobby=True))
    g0 = lobby.gold.copy()
    for _ in range(TICK_RATE):
        lobby.step(DT)
    assert (lobby.gold == g0).all()                                # au salon : rien
