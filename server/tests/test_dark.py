"""Spectres et chevaliers noirs (content/dark.py)."""
import math

import numpy as np
import pytest

from app.content import dark as dk
from app.content import mobs as mb
from app.content.buildings import PALISADE, WALL
from app.content.units import KIND_INDEX
from app.sim import Settings, World
from tests.test_mobs import ARCHER, DT, MAGE, SWORD, empty_world, put
from tests.test_raiders import play, wall

KNIGHT = KIND_INDEX["knight"]


def block(w, dx=0.0, dy=-300.0, n=dk.BLOCK):
    return np.array([put(w, dk.KNIGHT, dx + 30 * (i % 4 - 1.5), dy - 40 * (i // 4)) for i in range(n)])


# --- vagues
def test_spectres_only_come_at_night_and_knights_by_the_dozen():
    waves = [n for n in range(1, 21) if mb.counts(n).get(dk.SPECTRE)]
    assert waves == [8, 11, 12, 15, 16, 19, 20]
    for n in range(1, 21):
        assert mb.counts(n, 1.3).get(dk.KNIGHT, 0) % dk.BLOCK == 0
    assert mb.counts(11).get(dk.KNIGHT) is None and mb.counts(12)[dk.KNIGHT] == dk.BLOCK


def test_a_block_leaves_from_one_gate_all_at_once():
    w = World(Settings(waves=20, seed=2, mobs=True))
    w._draw_roster(20)
    k = [s for t, s in w.next_queue if t == dk.KNIGHT]
    assert len(k) == 48 and all(len(set(k[i:i + 12])) == 1 for i in range(0, 48, 12))
    q = [(1, 0)] * 3 + [(dk.KNIGHT, 1)] * 12 + [(1, 0)]
    assert dk.Dark.whole(q, 2) == 2 and dk.Dark.whole(q, 4) == 15 and dk.Dark.whole(q, 15) == 15


# --- spectre
def test_a_spectre_goes_back_and_forth_through_the_ranks_and_drains_morale():
    w = empty_world(SWORD)
    s = put(w, dk.SPECTRE, 0, -150)
    w.hp[[s, put(w, dk.SPECTRE, 20, -150), put(w, dk.SPECTRE, -20, -150)]] = 1e9
    morale, side = float(w.reg_morale[0]), []
    for _ in range(20):
        play(w, 0.5)
        side.append(w.y[s] > w.reg_cy[0])
    assert np.diff(np.array(side, dtype=int)).any() and (np.diff(np.array(side, dtype=int)) < 0).any()
    assert w.reg_morale[0] < morale - 2


def test_it_crosses_a_palisade_but_not_a_rampart():
    for kind, through in ((PALISADE, True), (WALL, False)):
        w = empty_world(SWORD)
        wall(w, dy=-150, n=25, btype=kind)
        s = put(w, dk.SPECTRE, 0, -300)
        w.hp[s] = 1e9
        play(w, 5)
        assert (w.y[s] > w.by - 850) == through, kind
        assert (w.b_hp[w.b_type == kind] < 1).sum() == 0


@pytest.mark.parametrize("kind, part", [(ARCHER, dk.THIN), (MAGE, 1.0), (SWORD, dk.THIN)])
def test_ordinary_weapons_hardly_touch_it(kind, part):
    def loss(monster):
        w = empty_world(kind)
        u = put(w, monster, 0, -40 if kind == SWORD else -100)
        w.kind[u] = monster
        w.hp[u] = 1e6
        w.ks[monster] = w.ks[KIND_INDEX["orc"]]
        w.mobs.any = False
        w.step(DT)
        return 1e6 - w.hp[u]
    assert loss(dk.SPECTRE) == pytest.approx(part * loss(KIND_INDEX["orc"]), rel=0.02)


# --- chevaliers noirs
def test_they_close_ranks_and_march_together():
    w = empty_world()
    u = block(w, dy=-900)
    play(w, 8)
    b = w.dark.block[u]
    assert b.min() >= 0 and len(set(b.tolist())) == 1
    a = w.dark.heading[int(b[0])]
    ahead = w.x[u] * math.cos(a) + w.y[u] * math.sin(a)
    aside = -w.x[u] * math.sin(a) + w.y[u] * math.cos(a)
    assert np.ptp(ahead) < 40 and 80 < np.ptp(aside) < 135      # deux rangs de six


def test_only_the_face_of_the_block_is_covered():
    w = empty_world()
    u = block(w)
    play(w, 0.1)
    a = w.dark.heading[int(w.dark.block[u[0]])]
    one, dull = u[:1], np.array([True])

    def at(t, dull=dull):
        return w.dark.cover(dull, one, w.x[one] + 90 * math.cos(a + t), w.y[one] + 90 * math.sin(a + t))[0]
    assert [at(0), at(0.9), at(1.6), at(3.1)] == [dk.GUARD, dk.GUARD, 1, 1]
    assert at(0, np.array([False])) == 1                         # magie, explosion
    w.alive[u[5:]] = False
    w.dark.step()
    assert at(0) == 1 and not w.dark.heading                     # à cinq, il est rompu


def test_a_block_in_combat_does_not_turn_its_back():
    w = empty_world(SWORD)
    u = block(w, dy=-130)
    w.hp[w.team == 0] = 1e6
    w.hp[u] = 1e6
    play(w, 6)
    b = int(w.dark.block[u[0]])
    a = w.dark.heading[b]
    assert math.sin(a) > 0.9                                     # face au régiment, au sud
    r = w._new_regiment(0, KNIGHT, float(w.x[u].mean()), float(w.y[u].mean()) - 60, math.pi / 2, state=0)
    for s in range(15):
        i = w._spawn(0, KNIGHT, *w._slot_pos(r, s), reg=r, slot=s)
        w.hp[i] = 1e6
    play(w, 3)
    assert w.dark.heading[b] == pytest.approx(a, abs=0.25)


def test_a_reused_number_is_not_in_the_old_block():
    w = empty_world()
    u = block(w)
    play(w, 0.1)
    w.alive[u[0]] = False
    n = w._spawn(1, KIND_INDEX["orc"], w.bx, w.by - 900)
    assert w.dark.block[n] < 0


@pytest.mark.parametrize("name", ["grand-carrefour", "carrefour"])
def test_on_a_real_map_a_block_is_born_formed_and_stays_so_on_the_way(name):
    w = World(Settings(waves=20, seed=4, mobs=True, map=name))
    w.alive[:] = False
    w.timer = 1e9
    w._spawn_monsters(0, [dk.KNIGHT] * 24, 0)
    u = np.flatnonzero(w.alive & (w.kind == dk.KNIGHT))
    w.team[u] = 1
    start = np.hypot(w.x[u] - w.bx, w.y[u] - w.by).mean()
    play(w, 25)
    assert sorted(np.bincount(w.dark.block[u]).tolist()) == [12, 12]
    for b in w.dark.heading:
        m = u[w.dark.block[u] == b]
        assert np.hypot(np.ptp(w.x[m]), np.ptp(w.y[m])) < 190
    assert np.hypot(w.x[u] - w.bx, w.y[u] - w.by).mean() < start - 300
