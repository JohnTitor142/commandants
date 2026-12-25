"""Champions de la horde (content/champions.py) : tirage, annonce, pouvoirs, butin."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.content import champions as chp
from app.content.units import GOLD_BY_KIND, XP_BY_KIND
from app.sim import ARCHER, DPS, HP, ORC, RAT, SPEED, SWORD, Settings, World
from tests.test_sim import DT


def _world(**kw):
    w = World(Settings(monsters=4000, waves=20, map="grand-carrefour", champions=True, **kw))
    w.humans[0] = "J"
    return w


def _champ(w, trait, x, y, kind=ORC):
    u = w._spawn(1, kind, x, y)
    w.champions.crown(u, trait)
    return u


def _empty(**kw):
    """Aucune troupe, aucun monstre : on pose ce qu'il faut."""
    w = _world(**kw)
    w.alive[:] = False
    w.phase, w.wave, w.wave_left, w.wave_queue = sim.PHASE_WAVE, 3, 1, []
    w.champions.due = []
    return w


def _spot(w):
    x, y, *_ = w.map.spawns[0]
    return float(np.clip(x, 400, w.w - 400)), float(np.clip(y, 400, w.h - 400))


def test_every_third_wave_except_boss_waves():
    w = _world()
    waves = {}
    for n in range(1, 21):
        w._draw_roster(n)
        waves[n] = w.champions.next
    assert [n for n, c in waves.items() if c] == [3, 6, 9, 12, 18]
    assert [len(waves[n]) for n in (3, 9, 18)] == [1, 2, 3]
    assert len({t for _, t, _ in waves[18]}) == 3                      # jamais deux fois le même pouvoir
    assert not World(Settings(monsters=100, waves=20, champions=False)).champions.next


def test_announced_counted_and_released_in_the_middle_of_the_wave():
    w = _world()
    w.wave = 2
    w._draw_roster(3)
    (kind, trait, at), = w.champions.next
    said = [(s["spawn"], c) for s in w.incoming_state() for c in s["champs"]]
    assert said == [(at, [kind, trait])]
    total = w.game_state()["next"][1]
    assert total == w.next_base.sum() + len(w.next_queue) + 1
    w.timer = 0.0
    w._update_waves(DT, 0)
    w.tick = 1
    assert w.game_state()["left"] == total == w.game_state()["next"][1]
    assert not len(w.champions.units())
    w.wave_left = int(0.7 * w.wave_left)
    w._update_waves(DT, 0)
    u, = w.champions.units()
    assert w.kind[u] == kind and w.champions.trait[u] == trait and w.game_state()["next"][1] == total
    (state,) = w.game_state()["champs"]
    assert state[:4] == [u, kind, trait, 100]


def test_a_wave_does_not_end_before_its_champion_came_out():
    w = _empty()
    w.wave_left, w.champions.due, w.tick = 0, [(ORC, chp.FAST, 0)], 1
    w.champions.size = 100
    w.alive[:] = True                                                  # plus de place : il attend
    w._update_waves(DT, 0)
    assert w.phase == sim.PHASE_WAVE and w.champions.due


def test_a_reused_number_is_an_ordinary_monster():
    w = _empty()
    x, y = _spot(w)
    u = _champ(w, chp.ARMORED, x, y)
    w.alive[u] = False
    assert w._spawn(1, ORC, x, y) == u
    assert not len(w.champions.units()) and w.hp[u] == w.ks[ORC, HP] and w.u_atk[u] == 1
    w.alive[u] = False
    w.champions.crown(u, chp.FAST)
    w._spawn_monsters(0, [RAT], 0)
    assert not len(w.champions.units()) and w.champions.prize[u] == 1


def test_fast_one_drags_the_horde_along():
    w = _empty()
    x, y = _spot(w)
    u = _champ(w, chp.FAST, x, y)
    near, far = w._spawn(1, ORC, x + 100, y), w._spawn(1, ORC, x + 400, y)
    boss = w._spawn(1, sim.WARLORD, x, y + 60)
    assert w.champions.pace(np.array([u, near, far, boss])).tolist() == [chp.HASTE, chp.HASTE, 1.0, 1.0]
    w.step(DT)
    speed = np.hypot(w.vx, w.vy)
    assert speed[near] == pytest.approx(chp.HASTE * speed[far], rel=1e-6) and speed[far] <= w.ks[ORC, SPEED] * 1.2


def test_healer_mends_the_horde_but_neither_bosses_nor_champions():
    w = _empty()
    x, y = _spot(w)
    u = _champ(w, chp.HEALER, x, y)
    ids = [u, w._spawn(1, ORC, x + 100, y), w._spawn(1, ORC, x + 400, y), w._spawn(1, sim.WARLORD, x, y + 60)]
    w.hp[ids] = 50.0
    w._shaman_heal(np.array(ids), 1.0)
    assert w.hp[ids].tolist() == [50.0, pytest.approx(50 + chp.HEAL * w.ks[ORC, HP]), 50.0, 50.0]


def test_a_shaman_never_cuts_a_champion_down_to_its_kind():
    w = _empty()
    x, y = _spot(w)
    u, sh = _champ(w, chp.FAST, x, y), w._spawn(1, sim.SHAMAN, x + 20, y)
    top = w.hp[u]
    w._shaman_heal(np.array([u, sh]), 1.0)
    assert w.hp[u] == top > w.ks[ORC, HP] and w.unit_max_hp(u) == top


@pytest.mark.parametrize("kind,part", [(ARCHER, chp.ARMOR), (SWORD, 1.0), (sim.MAGE, 1.0)])
def test_armor_stops_half_of_the_arrows_only(kind, part):
    lost = []
    for trait in (chp.FAST, chp.ARMORED):
        w = _world()
        r = int(np.flatnonzero((w.reg_kind == kind) & (w.reg_state == sim.REG_LINE))[0])
        men = np.flatnonzero(w.alive & (w.reg == r))
        w.alive[:] = False
        w.alive[men[0]] = True
        w.phase, w.wave, w.wave_left = sim.PHASE_WAVE, 3, 1
        u = _champ(w, trait, float(w.x[men[0]]) + 15, float(w.y[men[0]]))
        w.ks[ORC, SPEED] = 0
        hp = w.hp[u]
        w.step(DT)
        lost.append(hp - w.hp[u])
    assert lost[0] > 0 and lost[1] == pytest.approx(part * lost[0])


def test_tower_shots_are_halved_too():
    w = _empty()
    x, y = _spot(w)
    ids = np.array([_champ(w, chp.ARMORED, x, y), _champ(w, chp.HEALER, x, y)])
    assert w.champions.armor(ids).tolist() == [chp.ARMOR, 1.0]


def test_its_blows_are_heavier_and_it_costs_more_at_the_castle():
    w = _empty()
    u = _champ(w, chp.FAST, w.bx + 5, w.by)
    assert w.ks[ORC, DPS] * w.u_atk[u] == pytest.approx(chp.BLOW + chp.BLOW_WAVE * 3)
    w.step(DT)
    assert w.base_hp == sim.BASE_HP - sim.BASE_DMG[ORC] - chp.TOLL and not w.alive[u]


def test_killed_by_a_spell_it_pays_its_prize():
    w = _empty()
    w.day_t = 0.1
    x, y = _spot(w)
    u = _champ(w, chp.HEALER, x, y)
    gold, xp = float(w.gold[0]), w.heroes[0].xp
    w.hit_units(0, np.array([u]), 1e9)
    w.fx_out.clear()
    w.step(DT)
    prize = chp.GOLD + chp.GOLD_WAVE * 3
    assert w.gold[0] - gold == pytest.approx(prize, rel=0.02)
    assert w.heroes[0].xp - xp == pytest.approx(prize * XP_BY_KIND[ORC] / GOLD_BY_KIND[ORC])
    assert [m["stage"] for m in w.fx_out if m["t"] == "champion"] == ["down"]
    assert not w.champions.any
