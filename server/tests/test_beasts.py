"""Bêtes sauvages (17/12/2026) : loups et araignées, monstres spéciaux lâchés au fil des vagues."""
from __future__ import annotations

import numpy as np

from app import sim
from app.content import units
from app.sim import BEAST_SHARE, RAT, SPIDER, TICK_RATE, WARG, Settings, World, wave_special

DT = 1.0 / TICK_RATE


def test_they_are_monsters_at_the_end_of_the_registry():
    assert units.UNITS[WARG].id == "warg" and units.UNITS[SPIDER].id == "spider"
    assert WARG in units.MONSTER_KINDS and SPIDER in units.MONSTER_KINDS
    assert sim.KIND_STATS[WARG, 0] > sim.KIND_STATS[RAT, 0]               # le loup court plus vite qu'un rat
    assert sim.KIND_STATS[SPIDER, 1] < sim.KIND_STATS[WARG, 1]            # l'araignée est fragile…
    assert sim.KIND_STATS[SPIDER, 2] > sim.KIND_STATS[RAT, 2]             # … mais mord plus fort qu'un rat


def test_wolves_from_wave_3_spiders_from_wave_4_growing_with_the_wave():
    assert WARG not in wave_special(2) and SPIDER not in wave_special(3)
    base = lambda n: sim.WAVE_BASE + sim.WAVE_GROWTH * (n - 1)          # noqa: E731
    assert wave_special(3).count(WARG) == round(BEAST_SHARE[WARG] * base(3))
    assert wave_special(4).count(SPIDER) == round(BEAST_SHARE[SPIDER] * base(4))
    assert wave_special(12).count(WARG) > wave_special(4).count(WARG)
    assert wave_special(6, 2.0).count(SPIDER) == round(2 * BEAST_SHARE[SPIDER] * base(6))


def test_a_wave_releases_them_into_the_world():
    w = World(Settings(monsters=0, waves=20))
    w.wave, w.timer = 3, 0.0                       # la pause avant la vague 4 se termine
    for _ in range(40 * TICK_RATE):
        w.step(DT)
        k = w.kind[w.alive & (w.team == 1)]
        if (k == WARG).any() and (k == SPIDER).any():
            break
    k = w.kind[w.alive & (w.team == 1)]
    assert (k == WARG).any() and (k == SPIDER).any()
    assert np.isin(k, units.MONSTER_KINDS).all()
