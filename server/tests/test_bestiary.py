"""Bestiaire (étape 4c) : chaman qui soigne, troll à coup de zone, cracheur, boss et division de la Mère-Gelée."""
from __future__ import annotations

import numpy as np

from app.content import units
from app.sim import (
    COLOSSUS,
    GOBLIN,
    JELLY,
    MOTHER,
    PHASE_WAVE,
    SHAMAN,
    SPITTER,
    SWORD,
    TICK_RATE,
    TROLL,
    WARLORD,
    WORM,
    Settings,
    World,
    wave_special,
)

DT = 1.0 / TICK_RATE


def run(w: World, seconds: float) -> None:
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def world() -> World:
    w = World(Settings(monsters=0, waves=20, lobby=False))
    w.step(DT)
    return w


def line_soldiers(w: World):
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == SWORD) & (w.reg_state == 0))[0])
    return r, np.flatnonzero(w.alive & (w.reg == r))


def test_registry_is_valid_and_bosses_are_flagged():
    assert units.validate() == []
    last = (units.KIND_INDEX[i] for i in ("lich", "dragon"))
    assert (MOTHER, WARLORD, units.KIND_INDEX["queen"], COLOSSUS, WORM, *last) == units.BOSS_KINDS
    assert units.SPLIT_KIND[MOTHER] == JELLY and units.SPLIT_COUNT[MOTHER] == 8


def test_wave_special_plan():
    assert wave_special(1) == []
    assert wave_special(2) == [SPITTER] * 4
    assert wave_special(3).count(SHAMAN) == 1 and SPITTER in wave_special(3) and TROLL not in wave_special(3)
    assert wave_special(5)[0] == MOTHER                               # le boss sort en premier
    assert wave_special(10)[0] == WARLORD and wave_special(20).count(WARLORD) == 2
    assert SHAMAN in wave_special(9) and TROLL in wave_special(9)    # plus de vague de volants sans spéciaux
    assert wave_special(8).count(TROLL) == 2
    assert wave_special(8, 2.0).count(TROLL) == 4                     # la difficulté multiplie


def test_specials_are_released_and_the_wave_waits_for_them():
    w = world()
    w.wave = 4
    w.phase, w.timer = "pause", 0.0
    run(w, 0.2)                                                       # la vague 5 démarre : un boss + des spéciaux
    assert w.wave == 5 and w.phase == PHASE_WAVE and w.wave_queue
    run(w, 2.0)
    kinds = w.kind[w.alive & (w.team == 1)]
    assert (kinds == MOTHER).sum() == 1                               # le boss est déjà sorti
    run(w, 25)
    assert not w.wave_queue                                           # tout est sorti
    assert w.game_state()["left"] >= 1


def test_shaman_heals_nearby_monsters_but_not_bosses():
    w = world()
    sh = w._spawn(1, SHAMAN, 2000.0, 1500.0)
    g = w._spawn(1, GOBLIN, 2050.0, 1500.0)
    far = w._spawn(1, GOBLIN, 2600.0, 1500.0)
    boss = w._spawn(1, MOTHER, 2060.0, 1520.0)
    for i in (g, far, boss):
        w.hp[i] *= 0.5
    boss_hp = float(w.hp[boss])
    w.vx[:] = w.vy[:] = 0
    w._shaman_heal(np.array([sh, g, far, boss]), 1.0)
    assert w.hp[g] > 0.5 * units.KIND_STATS[GOBLIN, units.HP]
    assert w.hp[far] == 0.5 * units.KIND_STATS[GOBLIN, units.HP]
    assert w.hp[boss] == boss_hp


def test_troll_splash_and_morale_drain():
    w = world()
    r, soldiers = line_soldiers(w)
    victim = int(soldiers[0])
    near = [int(s) for s in soldiers if s != victim and np.hypot(w.x[s] - w.x[victim], w.y[s] - w.y[victim]) < 40]
    assert near
    troll = w._spawn(1, TROLL, float(w.x[victim]) + 10, float(w.y[victim]))
    dmg = np.zeros(len(w.alive))
    m0 = float(w.reg_morale[r])
    w._monster_specials(np.array([troll]), np.array([victim]), dmg, 1.0)
    assert dmg[near[0]] > 0 and dmg[victim] == 0  # le voisin est touché
    assert w.reg_morale[r] < m0                                       # et le régiment perd du moral


def test_spitter_shoots_visibly():
    w = world()
    r, soldiers = line_soldiers(w)
    sp = w._spawn(1, SPITTER, float(w.x[soldiers[0]]) + 120, float(w.y[soldiers[0]]))
    w.shot_t[sp] = 99.0
    tgt = np.full(len(w.alive), -1)
    tgt[sp] = int(soldiers[0])
    w._visible_shots(np.array([sp]), tgt, DT)
    assert len(w._shots) == 1 and int(w._shots[0][0][0]) == sp


def test_mother_jelly_splits_on_death_on_the_same_path():
    w = world()
    boss = w._spawn(1, MOTHER, 3000.0, 1500.0)
    w.m_seg[boss], w.m_lane[boss] = 3, 7.0
    w.hp[boss] = 0.0
    w.step(DT)
    jellies = np.flatnonzero(w.alive & (w.kind == JELLY))
    assert len(jellies) == 8
    assert (w.m_seg[jellies] == 3).all() and (w.m_lane[jellies] == 7.0).all()
    assert not (w.alive & (w.kind == MOTHER)).any()


def test_boss_bars_are_public():
    w = world()
    assert w.game_state()["bosses"] == []
    b = w._spawn(1, MOTHER, 3000.0, 1500.0)
    w.hp[b] *= 0.25
    w._spawn(1, WARLORD, 3100.0, 1500.0)
    assert w.game_state()["bosses"] == [[MOTHER, 25], [WARLORD, 100]]
