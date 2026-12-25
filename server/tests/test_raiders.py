"""Sapeur gobelin, rôdeur et baliste orque (content/raiders.py)."""
import math

import numpy as np
import pytest

from app.content import raiders as rd
from app.content.buildings import BUILDINGS, PALISADE, TOWER, WALL
from app.content.units import HP, KIND_INDEX
from app.sim import OWNERS, RAT, TICK_RATE, ZONE
from tests.test_mobs import ARCHER, DT, SWORD, empty_world, put

ORC = KIND_INDEX["orc"]


def wall(w, dy=-300.0, n=7, btype=WALL):
    out = [w._add_building(btype, 0, w.bx + 32 * (i - n // 2), w.by - 700 + dy, done=True) for i in range(n)]
    w.ramparts.refresh()
    return out


def play(w, secs, until=None):
    """Joue `secs` s (ou jusqu'à `until`) ; renvoie les messages d'effet."""
    seen = []
    for _ in range(int(secs * TICK_RATE)):
        w.step(DT)
        seen += w.fx_out
        w.fx_out.clear()
        if until and until():
            break
    return seen


def stages(msgs, t="sapper"):
    return [m["stage"] for m in msgs if m["t"] == t]


# --- sapeur gobelin
def test_a_sapper_runs_past_the_soldiers_and_blows_a_third_of_the_wall():
    w = empty_world(SWORD)                                   # le régiment est 300 px derrière le mur
    walls = wall(w)
    s = put(w, rd.SAPPER, 0, -600)
    msgs = play(w, 14, lambda: not w.alive[s])
    assert stages(msgs) == ["fuse", "boom"] and w.leaks == 0
    hp = w.b_hp[walls]
    assert sorted(BUILDINGS[WALL].hp - hp)[-1] == pytest.approx(rd.BLAST_WORK) and (hp < BUILDINGS[WALL].hp).sum() == 1


def test_shot_at_the_foot_of_the_wall_he_does_half_the_harm():
    w = empty_world()
    walls = wall(w)
    s = put(w, rd.SAPPER, 0, -400)
    play(w, 10, lambda: w.raiders.fuse[s] > 0)
    w.hp[s] = 0
    play(w, 0.1)
    assert (BUILDINGS[WALL].hp - w.b_hp[walls]).max() == pytest.approx(rd.BLAST_WORK / 2)


def test_a_palisade_does_not_survive_and_the_owner_masonry_counts():
    w = empty_world()
    walls = wall(w, btype=PALISADE)
    s = put(w, rd.SAPPER, 0, -400)
    play(w, 10, lambda: not w.alive[s])
    assert (w.b_type[walls] == -1).sum() == 1
    w = empty_world()
    tower = w._add_building(TOWER, 0, w.bx, w.by - 1000, done=True)
    w.res_bld[:] = 0.5
    w.hit_building(tower, 100)
    assert w.b_hp[tower] == pytest.approx(BUILDINGS[TOWER].hp - 50)


def test_without_any_work_he_goes_to_the_castle_and_ignores_the_line():
    w = empty_world(SWORD)
    s = put(w, rd.SAPPER, 200, -100)                         # le régiment est à moins de 240 px : il ne s'y jette pas
    x0 = w.x[s]
    play(w, 1.0)
    assert w.raiders.goal[s] == -1
    assert abs(w.x[s] - x0) < 40 and w.y[s] > w.by - 790


def test_killed_on_the_way_he_blows_up_among_his_own():
    w = empty_world(ARCHER)
    s = put(w, rd.SAPPER, 0, -170)
    rats = [put(w, RAT, dx, -195) for dx in (-30, 30)]
    orc, far = put(w, ORC, 20, -200), put(w, ORC, 200, -170)
    for u in (s, *rats, orc, far):
        w.ice_t[u], w.slow[u] = 99.0, 0.0
    w.hp[s] = 0.1
    w.hp[orc] = w.hp[far] = 1e5
    gold = w.gold[0]
    msgs = play(w, 3, lambda: not w.alive[s])
    assert stages(msgs) == ["boom"]
    before = w.hp[[orc, far]].copy()
    play(w, 2 * DT)
    hurt = before - w.hp[[orc, far]]
    assert hurt[0] > rd.BLAST_HORDE * 0.9 * w.s.monster_hp and hurt[1] < 60
    assert not w.alive[rats].any() and w.gold[0] > gold      # les rats emportés paient celui qui l'a abattu


def test_a_chain_of_sappers_goes_off_together():
    w = empty_world(ARCHER)
    line = [put(w, rd.SAPPER, 0, -170 - 40 * i) for i in range(4)]
    w.ice_t[line], w.slow[line] = 99.0, 0.0
    w.hp[line[0]] = 0.1
    play(w, 3, lambda: not w.alive[line[0]])
    play(w, 4 * DT)
    assert not w.alive[line].any()


def test_a_wall_protects_those_behind_it_and_on_top():
    w = empty_world(ARCHER)
    wall(w, dy=-30)                                          # collé devant les archers
    men = np.flatnonzero(w.alive & (w.team == 0))
    near = men[np.hypot(w.x[men] - w.bx, w.y[men] - (w.by - 758)) < rd.BLAST_R]
    assert len(near) > 3
    full = w.hp[men].copy()
    w.raiders.late.append((w.bx, w.by - 758, 0, rd.TOWER_SRC))
    w.raiders.burst()
    assert not w.aoe_dmg[men].any() and (w.hp[men] == full).all()
    w.raiders.late.append((w.bx, w.by - 690, 0, rd.TOWER_SRC))
    w.raiders.burst()
    assert (w.aoe_dmg[men] > 0).any()


# --- rôdeur
def shielded_archers():
    """Épéistes devant, archers 70 px derrière."""
    w = empty_world(SWORD, ARCHER)
    p = put(w, rd.PROWLER, 0, -80)
    w.hp[p] = 1e6
    return w, p


def test_a_prowler_leaps_over_the_line_to_the_archers():
    w, p = shielded_archers()
    msgs = play(w, 4, lambda: w.raiders.leap[p] > 0)
    leap = next(m for m in msgs if m["t"] == "prowl")
    assert math.hypot(leap["tx"] - leap["x"], leap["ty"] - leap["y"]) <= rd.LEAP + 1
    play(w, 1.3, lambda: w.raiders.leap[p] <= 0)
    assert w.y[p] == pytest.approx(leap["ty"], abs=14)
    play(w, 2)                                               # il reste dans les rangs, pas rejeté devant la ligne
    assert w.y[p] > w.by - 690
    archers = np.flatnonzero(w.team == 0)
    archers = archers[w.kind[archers] == ARCHER]
    assert (w.hp[archers] < w.ks[ARCHER, HP]).any() and w.raiders.rest[p] > 4


def test_he_needs_a_shooter_and_lands_only_on_free_ground():
    w = empty_world(SWORD)
    put(w, rd.PROWLER, 0, -80)
    assert not [m for m in play(w, 4) if m["t"] == "prowl"]
    w, p = shielded_archers()
    w.solid_at = lambda x, y: True
    assert not [m for m in play(w, 3) if m["t"] == "prowl"]


def test_a_rampart_really_protects_the_archers():
    for dy in (-60.0, 0.0):                                  # derrière le mur, puis dessus
        w = empty_world(ARCHER)
        wall(w, dy=dy, n=21)
        p = put(w, rd.PROWLER, 0, dy - 110)
        w.hp[p] = 1e6
        for _ in range(int(6 * TICK_RATE)):
            w.step(DT)
            if abs(w.x[p] - w.bx) < 300:                     # (il peut faire le tour du mur, pas le franchir)
                assert w.y[p] < w.by - 700 + dy + 5


def test_frost_drops_him_and_a_dead_target_is_forgotten():
    w, p = shielded_archers()
    play(w, 4, lambda: w.raiders.leap[p] > 0)
    w.freeze_units(np.array([p]), 1.0, 2.0)
    y = w.y[p]
    play(w, 0.5)
    assert w.raiders.leap[p] == 0 and w.y[p] == pytest.approx(y, abs=12)


# --- baliste orque
def test_a_ballista_stops_at_range_and_announces_its_bolt():
    w = empty_world(SWORD)
    b = put(w, rd.BALLISTA, 0, -540)
    msgs = play(w, 12, lambda: w.raiders.stand[b])
    bolt = next(m for m in msgs if m["t"] == "bolt")
    assert bolt["secs"] == rd.BOLT_WARN and math.hypot(w.x[b] - w.reg_cx[0], w.y[b] - w.reg_cy[0]) <= rd.STAND
    men = np.flatnonzero(w.alive & (w.team == 0))
    y = w.y[b]
    play(w, rd.BOLT_WARN - 0.2)
    assert (w.hp[men] == w.ks[SWORD, HP]).all()
    play(w, 0.4)
    lost = 1 - w.hp[men] / w.ks[SWORD, HP]
    assert lost.max() == pytest.approx(rd.BOLT_MEN) and 5 < (lost > 0).sum() <= len(men)
    more = [m for m in play(w, 12.5) if m["t"] == "bolt"]
    assert len(more) == 2 and w.y[b] == pytest.approx(y, abs=1)


def test_a_regiment_on_the_move_is_not_a_target_and_can_dodge():
    w = empty_world(SWORD)
    b = put(w, rd.BALLISTA, 0, -480)
    play(w, 3, lambda: w.raiders.stand[b])
    w.order_line(0, [0], w.bx + 700, w.by - 500, w.bx + 700, w.by - 500)
    men = np.flatnonzero(w.alive & (w.team == 0))
    play(w, 1.9)
    w.hp[men] = 1000.0
    play(w, 0.3)
    assert (w.hp[men] < 1000).sum() < 15
    w.raiders.rest[b] = 0.0
    assert not [m for m in play(w, 0.5) if m["t"] == "bolt"] and not w.raiders.stand[b]


def test_gripped_by_soldiers_it_neither_fires_nor_flees():
    w = empty_world(SWORD)
    b = put(w, rd.BALLISTA, 0, -45)
    x, y = w.x[b], w.y[b]
    far = w._add_building(TOWER, 0, w.bx, w.by - 1000, done=True)
    assert not [m for m in play(w, 5) if m["t"] == "bolt"] and w.b_hp[far] == BUILDINGS[TOWER].hp
    assert math.hypot(w.x[b] - x, w.y[b] - y) < 25 and w.hp[b] < 0.8 * w.ks[rd.BALLISTA, HP]


def test_its_bolts_break_a_wall_from_out_of_reach():
    w = empty_world()
    walls = wall(w)
    b = put(w, rd.BALLISTA, 0, -790)
    play(w, 8.5)
    assert BUILDINGS[WALL].hp - w.b_hp[walls].min() == pytest.approx(2 * rd.BOLT_WORK)
    w.alive[b] = False
    play(w, 2.5)
    assert not w.raiders.bolts


def test_a_reused_number_forgets_everything():
    w = empty_world()
    p = put(w, rd.PROWLER, 0, -150)
    r = w.raiders
    r.fuse[p], r.goal[p], r.leap[p], r.rest[p], r.stand[p], r.inside[p] = 1, 3, 1, 5, True, True
    w.alive[p] = False
    assert put(w, RAT, 0, -150) == p
    assert (r.fuse[p], r.goal[p], r.leap[p], r.rest[p], r.stand[p], r.inside[p]) == (-1, -1, 0, 0, False, False)
    assert OWNERS == 4 and not ZONE[rd.BALLISTA]
