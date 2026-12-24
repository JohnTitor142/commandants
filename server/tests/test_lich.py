"""Roi-liche (docs/FICHES_BOSS.md § 3, content/lich.py) : trois reliquaires le protègent, il relève les morts."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app import sim
from app.content import bossattacks as ba
from app.content import lich as li
from app.content.bestiary import bestiary
from app.content.relics import BOSS_DROP, LICH_DROP
from app.sim import ARCHER, HP, LICH, PHYLACTERY, RISEN, SWORD, Settings, World
from tests.test_sandworm import DT, X, Y, field, run, squad

pytestmark = pytest.mark.filterwarnings("error")


def arrived(w: World, x: float = X, y: float = Y, still: bool = False) -> int:
    if still:
        w.ks[LICH, sim.SPEED] = 0.0
    b = w._spawn(1, LICH, x, y)
    w.step(DT)
    return b


def lich(w: World):
    return w.liches.list[0]


def stages(w: World, stage: str) -> list[dict]:
    return [f for f in w.fx_out if f.get("t") == "lich" and f["stage"] == stage]


def test_it_arrives_with_three_shrines_away_from_the_castle_and_from_each_other():
    for name in ("grand-carrefour", "carrefour", "classique"):
        w = World(Settings(monsters=0, waves=20, lobby=False, map=name))
        w.step(DT)
        arrived(w, *w.map.spawns[0][:2])
        at = [(s.x, s.y) for s in lich(w).shrines]
        assert len(at) == 3, name
        for i, (x, y) in enumerate(at):
            assert math.hypot(x - w.bx, y - w.by) > 700, name
            assert not w.over_perch(x, y)
            assert all(math.hypot(x - a, y - b) >= 700 for a, b in at[:i]), name
        assert all((w.nests.guard == s.id).sum() == 1 + li.GUARDS for s in lich(w).shrines)
        assert len(stages(w, "arrive")[0]["at"]) == 3


def test_each_shrine_standing_makes_it_tougher():
    w = field()
    b = arrived(w)
    lost = []
    for left in (3, 2, 1, 0):
        w.step(DT)
        assert len(lich(w).shrines) == left
        w.x[b], w.y[b] = X, Y
        hp = w.hp[b]
        w.hit_units(0, np.array([b]), 100.0)
        w.step(DT)
        lost.append(round(float(hp - w.hp[b])))
        if left:
            w.hit_unit(0, lich(w).shrines[0].unit, 1e6)
            w.step(DT)
    assert lost == [40, 60, 80, 100]
    assert [f["left"] for f in stages(w, "broken")] == [2, 1, 0]


def test_a_vulnerability_multiplies_the_shield_instead_of_removing_it():
    w = field()
    b = arrived(w)
    w.weaken_units(np.array([b]), 1.5, 2.0)
    run(w, 1)
    assert w.u_taken[b] == pytest.approx(0.6)
    run(w, 2)
    assert w.u_taken[b] == pytest.approx(0.4), "et le bouclier revient entier ensuite"


def test_its_shrines_die_with_it_and_their_guards_join_the_horde():
    w = field()
    b = arrived(w)
    units = [s.unit for s in lich(w).shrines]
    before = int(w._horde().sum())
    w.hit_unit(0, b, 1e9)
    run(w, 0.2)
    assert not w.liches.list and not w.alive[units].any() and not w.nests.camps()
    assert int(w._horde().sum()) == before - 1 + 3 * li.GUARDS
    assert len(stages(w, "fade")) == 3 and not stages(w, "broken")


def test_shrines_and_their_guards_do_not_hold_the_wave():
    w = field()
    arrived(w)
    assert w._horde().sum() == 1
    assert w.game_state()["left"] == 1 + w.wave_left


def test_it_raises_the_nearest_corpses_every_twelve_seconds_at_most_fifteen():
    w = field()
    b = arrived(w, still=True)
    stock = w.rules["undead"]
    x = X + np.arange(40) * 5.0
    stock.add(x, np.full(40, Y), np.full(40, SWORD))
    run(w, li.RAISE_FIRST + 0.1)
    up = np.flatnonzero(w.alive & (w.kind == RISEN) & (w.nests.guard < 0))
    assert len(up) == li.RAISE_N and (w.team[up] == 1).all()
    assert (stock.left > 0).sum() == 25, "ces corps sont dépensés pour tout le monde"
    run(w, li.RAISE_EVERY - 1)
    assert len(stages(w, "raise")) == 1
    run(w, 1.1)
    assert len(stages(w, "raise")) == 2
    assert w.alive[b]


def test_without_bodies_it_waits_for_the_first_one():
    w = field()
    b = arrived(w, still=True)
    run(w, 20)
    assert not stages(w, "raise") and w.liches.state()[0]["raise"] == 0
    w.rules["undead"].add(w.x[[b]] + 50, w.y[[b]], np.array([SWORD]))
    w.step(DT)
    assert len(stages(w, "raise")) == 1


def test_soldiers_leave_bodies_only_while_it_is_there_and_the_risen_never_do():
    w = field()
    _, men = squad(w, X + 1500, Y)
    stock = w.rules["undead"]
    w.aoe_dmg[men[0]] = 1e6
    w.aoe_hit = True
    w.step(DT)
    assert not (stock.left > 0).any()
    b = arrived(w)
    w.aoe_dmg[men[1]] = 1e6
    w.aoe_hit = True
    w.step(DT)
    assert (stock.left > 0).sum() == 1
    guard = int(np.flatnonzero(w.alive & (w.kind == RISEN))[0])
    w.hit_unit(0, guard, 1e6)
    w.step(DT)
    assert not w.alive[guard] and (stock.left > 0).sum() == 1
    assert w.alive[b]


def test_a_right_click_sends_regiments_to_break_a_shrine():
    w = field()
    w.ks[RISEN, sim.DPS] = 0.0
    arrived(w)
    s = lich(w).shrines[0]
    r, _ = squad(w, s.x - 250, s.y, SWORD)
    a, _ = squad(w, s.x - 250, s.y + 200, ARCHER)
    assert w.order_raid(0, [r, a], s.id) == [r, a]
    w.ks[PHYLACTERY, HP] = w.hp[s.unit] = 1500.0
    run(w, 40)
    assert s not in lich(w).shrines
    assert w.gold[0] > 0


def test_it_never_walks_like_a_shrine_and_its_shrines_never_move():
    w = field()
    b = arrived(w)
    at = [(w.x[s.unit], w.y[s.unit]) for s in lich(w).shrines]
    squad(w, X + 1500, Y)
    x, y = float(w.x[b]), float(w.y[b])
    run(w, 3)
    assert math.hypot(w.x[b] - x, w.y[b] - y) > 60
    assert at == [(w.x[s.unit], w.y[s.unit]) for s in lich(w).shrines]


def test_its_ring_spares_those_who_hold_him_at_close_quarters():
    scythe, mark = ba.ATTACKS[LICH]
    inside = ba.inside(scythe.shape, scythe.params, 0.0, 0.0, np.array([60.0, 200.0, 350.0]), np.zeros(3))
    assert inside.tolist() == [False, True, False]
    assert mark.chase > 0


def test_it_leaves_twice_as_many_relics():
    w = field()
    b = arrived(w)
    w.relics.boss_down(np.array([b]))
    assert len(w.relics.ground) == LICH_DROP == 2 * BOSS_DROP


def test_what_the_players_see():
    w = field()
    b = arrived(w)
    g = json.loads(json.dumps(w.game_state()))
    k = g["lich"][0]
    assert k["u"] == b and k["taken"] == 0.4 and len(k["shrines"]) == 3
    assert k["shrines"][0]["hp"] == 100 and k["shrines"][0]["guards"] == li.GUARDS
    assert g["bosses"] == [[LICH, 100]] and not g["nests"]
    sheets = {s["id"]: s for s in bestiary(w.ks)}
    assert sheets["lich"]["boss"] and sheets["lich"]["shield"] == [1.0, 0.8, 0.6, 0.4]
    assert sheets["risen"]["shield"] is None
