"""Jour et nuit : deux vagues de jour, deux de nuit (content/daytime.py, World._update_day)."""
import numpy as np
import pytest

from app import sim
from app.content.daytime import CYCLE, clock, height, is_night


def test_two_day_waves_then_two_night_waves():
    nights = [is_night(clock(n, 0.5, pause=False)) for n in range(1, 21)]
    assert nights == [False, False, True, True] * 5


@pytest.mark.parametrize("wave", range(1, 9))
def test_a_wave_and_the_pause_before_it_stay_in_the_same_period(wave):
    seen = [clock(wave, p, pause) for pause in (True, False) for p in np.linspace(0, 1, 21)]
    assert len({is_night(t) for t in seen}) == 1
    assert seen == sorted(seen) and seen[0] >= 0 and seen[-1] < 1


def test_the_clock_never_goes_backwards_over_a_whole_cycle():
    seen = [clock(w, p, pause) for w in range(1, CYCLE + 1) for pause in (True, False) for p in np.linspace(0, 1, 11)]
    assert seen == sorted(seen)


def test_noon_and_midnight_fall_between_the_two_waves_of_a_period():
    assert height(clock(2, 0.0, pause=True)) == pytest.approx(1.0)
    assert height(clock(4, 0.0, pause=True)) == pytest.approx(-1.0)


def make(**kw):
    return sim.World(sim.Settings(monsters=200, waves=20, seed=1, **kw))


def finish_wave(w):
    """Tue toute la horde, réserves comprises, jusqu'à la pause suivante."""
    seen = []
    while w.phase != sim.PHASE_PAUSE:
        w.hp[w.alive & (w.team == 1)] = 0.0
        w.step(0.05)
        seen.append(w.day_t)
    return seen


def test_the_game_goes_from_day_to_night_and_back():
    w = make()
    assert w.game_state()["day"] == 0.0
    periods, last = [], -1.0
    for n in range(1, 6):
        w.timer = 0.05
        w.step(0.05)
        w.step(0.05)
        assert (w.phase, w.wave) == (sim.PHASE_WAVE, n)
        periods.append(is_night(w.day_t))
        seen = finish_wave(w)
        if n != 4:                                       # la 4e vague finie, un nouveau jour (t repart de 0)
            assert seen == sorted(seen)
        last = w.day_t
    assert periods == [False, False, True, True, False]
    assert 0 < last < 0.5


def test_dusk_falls_as_soon_as_the_second_wave_is_over():
    w = make()
    w.wave, w.phase = 1, sim.PHASE_PAUSE
    w.timer = 0.05
    w.step(0.05)
    w.step(0.05)
    assert w.wave == 2 and not is_night(w.day_t)
    finish_wave(w)
    w.step(0.05)
    assert w.phase == sim.PHASE_PAUSE and is_night(w.day_t)


def test_new_monsters_do_not_turn_the_clock_back():
    w = make()
    w.timer = 0.05
    for _ in range(3):
        w.step(0.05)
    w.wave_left //= 2
    w.step(0.05)
    t = w.day_t
    w.wave_left += 200
    w.step(0.05)
    assert w.day_t >= t


def test_endless_horde_stays_in_daylight():
    w = sim.World(sim.Settings(monsters=100, waves=0, seed=1))
    for _ in range(40):
        w.step(0.05)
    assert w.day_t == 0.0


def test_the_first_burst_does_not_advance_the_clock():
    w = sim.World(sim.Settings(waves=20, seed=1, difficulty=0.2))
    w.timer = 0.0
    while w.phase != sim.PHASE_WAVE or not (w.team[w.alive] == 1).any():
        w.step(0.05)
    assert w.day_p == 0.0 and w.day_t < 0.05
