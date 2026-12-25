"""Monstres à particularité (content/mobs.py) : porte-pavois, sanglier de guerre, troll des marais."""
import math

import numpy as np
import pytest

from app.content import mobs as mb
from app.content.formations import SQUARE
from app.content.units import GOLD_BY_KIND, HP, KIND_INDEX
from app.sim import CAP, GOBLIN, OWNERS, RAT, REG_EMPTY, REG_LINE, TICK_RATE, Settings, World, wave_plan, wave_special

DT = 1.0 / TICK_RATE
SWORD, SPEAR, ARCHER, MAGE = (KIND_INDEX[k] for k in ("sword", "spear", "archer", "mage"))


def empty_world(*kinds) -> World:
    """Un régiment par type demandé, au nord du QG, face au nord, et rien d'autre."""
    w = World(Settings(monsters=0, waves=0, seed=4, map="grand-carrefour"))
    w.alive[:] = False
    for r in np.flatnonzero(w.reg_state != REG_EMPTY):
        w._free_regiment(int(r))
    w.vacant = [[] for _ in range(OWNERS)]
    w.humans = {o: "J" for o in range(OWNERS)}
    w.gold[:] = 0
    w.hero_respawn[:] = 1e9
    for i, k in enumerate(kinds):
        r = w._new_regiment(0, k, w.bx, w.by - 700 + 70 * i, -math.pi / 2, state=REG_LINE)
        for s in range(int(w.reg_cap[r])):
            w._spawn(0, k, *w._slot_pos(r, s), reg=r, slot=s)
    w.step(DT)
    w.fx_out.clear()
    return w


def put(w, kind, dx, dy, face=math.pi / 2):
    i = w._spawn(1, kind, w.bx + dx, w.by - 700 + dy)
    w.face[i] = face
    return i


def test_they_replace_rats_and_goblins_of_the_same_value():
    for n in range(1, 21):
        special = [k for k in wave_special(n, mobs=True) if k in mb.FIRST]
        assert len(wave_special(n, mobs=True)) - len(wave_special(n)) == len(special)
        name, count, share = wave_plan(n, mobs=True)
        _, before, was = wave_plan(n)
        assert share.sum() == pytest.approx(1.0) and (share >= 0).all()
        lost = was * before - share * count
        assert abs(lost[2:]).max() < 1                       # ni orcs ni volants retirés
        value = sum(GOLD_BY_KIND[k] for k in special)
        if n < 4:
            assert not special and count == before
        elif n % 5:                                          # (une nuée a peu de gobelins : retrait plafonné)
            value = min(value, 0.6 * 3 * (was * before)[:2].min())
            assert lost[0] * GOLD_BY_KIND[RAT] + lost[1] * GOLD_BY_KIND[GOBLIN] == pytest.approx(value, rel=0.05)
    assert len(wave_special(8, 2.0, mobs=True)) == pytest.approx(2 * len(wave_special(8, mobs=True)), abs=4)


def test_a_pavise_stops_shots_from_the_front_and_shelters_followers():
    w = empty_world()
    p, orc, aside = put(w, mb.PAVISE, 0, 0), put(w, KIND_INDEX["orc"], 0, -40), put(w, KIND_INDEX["orc"], 60, 10)
    w.mobs._follow()
    assert w.mobs.behind[orc] == p and w.mobs.behind[aside] == -1
    t = np.array([p, orc, aside])
    front, back = np.full(3, w.by - 500), np.full(3, w.by - 1000)
    x = np.full(3, w.bx)
    assert w.mobs.cover(t, x, front).tolist() == pytest.approx([mb.COVER, mb.SHELTER, 1])
    assert w.mobs.cover(t, x, back).tolist() == [1, 1, 1]
    w.alive[p] = False
    assert w.mobs.cover(t, x, front)[1] == 1                 # lui tombé, plus d'abri


@pytest.mark.parametrize("kind, part", [(ARCHER, mb.COVER), (MAGE, 1.0)])
def test_only_direct_shots_are_stopped(kind, part):
    """Même tir contre un porte-pavois de face et de dos."""
    lost = []
    for face in (math.pi / 2, -math.pi / 2):
        w = empty_world(kind)
        p = put(w, mb.PAVISE, 0, -150)
        w.hp[p] = 1e6
        w.mobs._follow()
        for _ in range(20):
            w.face[p] = face
            w.step(DT)
        lost.append(1e6 - w.hp[p])
    assert lost[1] > 0 and lost[0] / lost[1] == pytest.approx(part, abs=0.05)


def test_followers_keep_behind_it():
    w = empty_world()
    p, orc, rat = put(w, mb.PAVISE, 0, 0), put(w, KIND_INDEX["orc"], 0, -40), put(w, RAT, 300, 0)
    w.mobs._follow()
    units = np.array([p, orc, rat])
    assert w.mobs.pace(units, np.array([45.0, 60.0, 95.0])).tolist() == [45.0, 45.0, 95.0]


def rush(w, b, secs=6.0):
    """Joue jusqu'à la fin de la charge ; renvoie les étapes annoncées."""
    stages = []
    for _ in range(int(secs * TICK_RATE)):
        w.step(DT)
        stages += [m["stage"] for m in w.fx_out if m["t"] == "boar" and m["u"] == b]
        w.fx_out.clear()
        if len(stages) > 1 and w.mobs.state[b] != mb.RUSHING:
            break
    return stages


def test_a_boar_ploughs_through_the_ranks_once_per_man():
    w = empty_world(SWORD)
    b = put(w, mb.BOAR, 0, -150)
    w.hp[b] = 1e6
    y0, men = w.y[b], np.flatnonzero(w.alive & (w.team == 0))
    full = w.hp[men].copy()
    assert rush(w, b) == ["scratch", "rush"]
    assert w.y[b] > y0 + 130                                 # il a traversé la ligne
    hurt = full - w.hp[men]
    assert 3 <= (hurt >= mb.RUSH_HIT * 0.9).sum() <= mb.RUSH_MEN + 3
    assert hurt.max() < 2 * mb.RUSH_HIT * w.s.monster_dps
    assert w.mobs.rest[b] > 6                                # il souffle avant de recommencer


def test_spears_impale_it_and_a_square_stops_it():
    w = empty_world(SPEAR)
    b = put(w, mb.BOAR, 0, -150)
    top = w.ks[mb.BOAR, HP]
    assert rush(w, b) == ["scratch", "rush", "spears"]
    w.step(DT)
    assert w.hp[b] <= top * (1 - mb.IMPALE) + 1 and w.mobs.state[b] == mb.STUNNED
    w = empty_world(SWORD)
    w.reg_form[0] = SQUARE
    b = put(w, mb.BOAR, 0, -190)
    w.hp[b] = 1e6
    assert rush(w, b)[-1] == "stopped"


def test_a_wall_knocks_it_out_and_frost_breaks_the_charge():
    w = empty_world(SWORD)
    b = put(w, mb.BOAR, 0, -150)
    solid = w.solid_at
    w.solid_at = lambda x, y: y > w.by - 700 - 80 or solid(x, y)
    assert rush(w, b) == ["scratch", "rush", "wall"]
    y = w.y[b]
    for _ in range(20):
        w.step(DT)
    assert w.y[b] == pytest.approx(y, abs=1.0)               # assommé : il ne bouge plus
    w = empty_world(SWORD)
    b = put(w, mb.BOAR, 0, -150)
    w.hp[b] = 1e6
    while w.mobs.state[b] != mb.RUSHING:
        w.step(DT)
    w.freeze_units(np.array([b]), 1.0, 0.5)
    w.step(DT)
    assert w.mobs.state[b] == mb.IDLE


def test_a_swamp_troll_grows_back_when_left_alone_unless_it_burns():
    w = empty_world()
    t = put(w, mb.SWAMP, 0, -300)
    top = w.ks[mb.SWAMP, HP]
    w.hp[t] = top / 2
    loss = np.zeros(CAP)
    loss[t] = 1.0
    w.mobs.hurt(loss)
    for _ in range(int(1.5 * TICK_RATE)):
        w.step(DT)
    assert w.hp[t] == pytest.approx(top / 2)
    for _ in range(int(3 * TICK_RATE)):
        w.step(DT)
    assert w.hp[t] > top * 0.58 and w.mobs.state_for_client()["grow"] == [t]
    w.ignite_units(0, np.array([t]), 1.0, 0.5)
    w.step(DT)
    w.step(DT)
    hp = w.hp[t]
    for _ in range(int(5 * TICK_RATE)):
        w.step(DT)
    assert w.hp[t] <= hp


def test_a_reused_number_forgets_everything():
    w = empty_world()
    b = put(w, mb.BOAR, 0, -150)
    w.mobs.state[b], w.mobs.behind[b], w.mobs.rest[b] = mb.STUNNED, 3, 5.0
    w.alive[b] = False
    assert put(w, RAT, 0, -150) == b
    assert w.mobs.state[b] == mb.IDLE and w.mobs.behind[b] == -1 and w.mobs.rest[b] == 0


def test_a_whole_wave_with_them_runs_and_is_announced():
    w = World(Settings(waves=20, seed=2, mobs=True))
    w.wave = 13
    w._draw_roster(14)
    seen = {k: n for s in w.incoming_state() for k, n in s["n"] if k in mb.FIRST}
    assert set(seen) == set(mb.FIRST)
    total = w.game_state()["next"][1]
    assert total == int(w.next_base.sum()) + len(w.next_queue) + w.champions.count
