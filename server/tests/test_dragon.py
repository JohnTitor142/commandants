"""Dragon de cendre (docs/FICHES_BOSS.md § 4, content/dragon.py) : les tireurs en vol, la mêlée au sol."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app import sim
from app.content import dragon as dr
from app.content.bestiary import bestiary
from app.sim import ARCHER, DRAGON, HP, SWORD, Settings, World
from tests.test_sandworm import DT, X, Y, announced, field, run, squad

pytestmark = pytest.mark.filterwarnings("error")


def arrive(w: World, x: float = X + 300, y: float = Y) -> tuple[int, dr.Dragon]:
    b = w._spawn(1, DRAGON, x, y)
    w.step(DT)
    return b, w.dragons.list[-1]


def landed(w: World, x: float, y: float, face: float = math.pi) -> tuple[int, dr.Dragon]:
    b, k = arrive(w, x, y)
    k.leg, k.passes = None, []
    w.x[b], w.y[b] = x, y
    w.dragons._landed(k)
    w.face[b] = face
    return b, k


def stages(w: World, stage: str) -> list[dict]:
    return [f for f in w.fx_out if f.get("t") == "dragon" and f["stage"] == stage]


def test_in_the_air_only_shooters_and_spells_hurt_it():
    w = field()
    _, men = squad(w, X, Y, SWORD)
    b, k = arrive(w, X, Y)
    k.phase, k.t, k.cd = "air", 50.0, 1e9
    full = w.hp[b]
    for _ in range(40):
        w.x[b], w.y[b] = w.x[men].mean(), w.y[men].mean()
        w.step(DT)
    assert w.u_air[b] and w.anim[b] == sim.ANIM_ROUT
    assert w.hp[b] == full and (w.hp[men] == w.ks[SWORD, HP]).all()        # il ne mord pas non plus
    squad(w, X - 120, Y, ARCHER)
    run(w, 2)
    assert w.hp[b] < full
    hp = w.hp[b]
    w.hit_unit(0, b, 500.0)
    w.step(DT)
    assert w.hp[b] <= hp - 500


def test_the_melee_under_it_still_fights_the_horde():
    w = field()
    _, men = squad(w, X, Y, SWORD)
    b, k = arrive(w, X, Y)
    k.phase, k.t, k.cd = "air", 50.0, 1e9
    o = w._spawn(1, sim.ORC, float(w.x[men[0]]) + 12, float(w.y[men[0]]))
    w.x[b], w.y[b] = w.x[men[0]], w.y[men[0]]                              # le dragon est plus près que l'orc
    hp = w.hp[o]
    w.step(DT)
    w.step(DT)
    assert w.hp[o] < hp


def test_on_the_ground_the_melee_reaches_it_and_it_takes_more():
    w = field()
    _, men = squad(w, X, Y, SWORD)
    b, k = landed(w, X + 60, Y)
    k.cd = 1e9
    full = w.hp[b]
    w.step(DT)
    assert not w.u_air[b] and w.u_taken[b] == dr.GROUND_TAKEN
    run(w, 2)
    assert w.hp[b] < full
    w.weaken_units(np.array([b]), 1.5, 1.0)                                  # la vulnérabilité d'un sort s'y ajoute
    w.step(DT)
    assert w.u_taken[b] == pytest.approx(dr.GROUND_TAKEN * 1.5)
    run(w, 1.2)
    assert w.u_taken[b] == pytest.approx(dr.GROUND_TAKEN)


def test_it_alternates_flight_and_ground_with_a_countdown():
    w = field()
    squad(w, X, Y, SWORD)
    w.ks[SWORD, HP] = 1e9
    w.ks[DRAGON, HP] = 1e9
    b, k = arrive(w, X + 1500, Y)
    assert w.dragons.state() == [{"u": b, "phase": "come", "left": None, "fury": False}]
    seen, t = [], 0.0
    while t < 75:
        w.hp[w.kind == SWORD] = 1e9
        w.step(DT)
        t += DT
        s = w.dragons.state()[0]
        if not seen or seen[-1][0] != s["phase"]:
            seen.append((s["phase"], round(t)))
            if s["phase"] != "come":
                assert s["left"] is not None
        assert w.alive[b]
    names = [p for p, _ in seen]
    assert names[:4] == ["come", "air", "ground", "air"]
    assert dr.AIR_TIME - 1 <= seen[2][1] - seen[1][1] <= dr.AIR_TIME + 5
    assert dr.GROUND_TIME - 1 <= seen[3][1] - seen[2][1] <= dr.GROUND_TIME + 6
    assert len([a for a in announced(w) if a["name"] == "Traînée de feu"]) >= 2
    assert stages(w, "arrive") and stages(w, "land") and stages(w, "up") and len(stages(w, "fire")) >= 2


def test_the_trail_follows_the_rank_then_the_ground_burns():
    w = field()
    r, men = squad(w, X, Y, SWORD)
    b, k = arrive(w, X + 200, Y)
    k.phase, k.t, k.cd = "air", 1e9, 0.0
    w.fx_out.clear()
    w.step(DT)
    (a,) = announced(w)
    assert a["shape"] == "line" and a["dur"] == 5.0
    assert abs(math.cos(a["p"][0] - float(w.reg_face[r]))) < 1e-3              # le long du rang
    mid = (a["x"] + math.cos(a["p"][0]) * 350, a["y"] + math.sin(a["p"][0]) * 350)
    assert math.hypot(mid[0] - X, mid[1] - Y) < 60                          # le régiment au milieu
    run(w, 4.8)
    assert (w.hp[men] == w.ks[SWORD, HP]).all() and not w.dragons.fires
    assert math.hypot(w.x[b] - a["x"], w.y[b] - a["y"]) < 25               # il est au départ, à l'heure
    run(w, 0.4)
    k.cd = 1e9
    after = w.hp[men].copy()
    assert (after < w.ks[SWORD, HP]).all() and w.dragons.fires
    run(w, 2)
    burnt = after - w.hp[men]
    assert (burnt > 0).all()                                                # ceux qui restent dans le feu brûlent
    run(w, dr.FIRE_TIME)
    assert not w.dragons.fires
    hp = w.hp[men].copy()
    run(w, 1)
    assert (w.hp[men] >= hp).all()


def test_in_a_fury_two_trails_cross():
    w = field()
    squad(w, X, Y, SWORD)
    b, k = arrive(w, X + 200, Y)
    w.hp[b] = 0.4 * w.ks[DRAGON, HP]
    w.step(DT)
    assert k.fury and stages(w, "fury")
    k.phase, k.t, k.cd = "air", dr.FURY_AIR, 0.0
    w.fx_out.clear()
    w.step(DT)
    one, two = announced(w)
    assert abs(math.cos(one["p"][0] - two["p"][0])) < 1e-3 and two["dur"] - one["dur"] == dr.CROSS
    run(w, two["dur"] + 0.1)
    assert len(w.dragons.fires) == 2
    assert math.hypot(w.x[b] - two["x"], w.y[b] - two["y"]) < 200             # le second passage part du bon bout


def test_it_breathes_ahead_and_sweeps_its_tail_behind():
    w = field()
    _, front = squad(w, X - 110, Y, SWORD)
    b, k = landed(w, X, Y)
    k.cd = 0.0
    w.ks[DRAGON, sim.DPS] = 0.0
    w.fx_out.clear()
    w.step(DT)
    (a,) = announced(w)
    assert a["name"] == "Souffle" and abs(abs(a["p"][0]) - math.pi) < 0.6
    at = (float(w.x[b]), float(w.y[b]))
    face = float(w.face[b])
    run(w, 4)
    assert (float(w.x[b]), float(w.y[b])) == at and float(w.face[b]) == face      # il ne bouge pas pendant l'annonce
    run(w, 1.5)
    # un régiment passe dans son dos : la queue, qui projette
    _, back = squad(w, float(w.x[b]) + 110, float(w.y[b]), SWORD)
    w.face[b], k.cd = math.pi, 0.0
    w.fx_out.clear()
    w.step(DT)
    (a,) = announced(w)
    assert a["name"] == "Coup de queue" and abs(math.cos(a["p"][0]) - 1) < 0.05
    run(w, 3.9)
    x0 = w.x[back].mean()
    run(w, 0.5)
    assert w.x[back].mean() > x0 + 20 and (w.hp[back] < w.ks[SWORD, HP]).any()
    # la fois d'après, il revient au souffle
    w.face[b], k.cd = math.pi, 0.0
    w.fx_out.clear()
    run(w, 1)
    assert announced(w)[0]["name"] == "Souffle"


def test_it_lands_where_the_melee_can_go():
    for name in ("grand-carrefour", "carrefour", "classique"):
        w = World(Settings(monsters=0, waves=20, lobby=False, map=name))
        w.step(DT)
        w.phase, w.wave, w.wave_left = sim.PHASE_WAVE, 19, 1
        b, k = arrive(w, *w.map.spawns[0][:2])
        for x, y in ((w.bx, w.by), (w.bx + 900, w.by), (w.bx, w.by - 700), (w.w - 100, w.h - 100)):
            k.leg = None
            w.x[b], w.y[b] = np.clip(x, 2, w.w - 2), np.clip(y, 2, w.h - 2)
            w.dragons._land(k, (0, float(w.x[b]), float(w.y[b])))
            assert not w.worms.solid(k.leg["x2"], k.leg["y2"]) and not w.over_perch(k.leg["x2"], k.leg["y2"]), name


def test_flying_over_the_castle_it_does_not_enter_it():
    w = field()
    b, k = arrive(w, 100, 100)
    k.phase, k.t, k.cd = "air", 1e9, 1e9
    squad(w, w.bx, w.by, SWORD)
    hq = w.base_hp
    for _ in range(20):
        w.x[b], w.y[b] = w.bx, w.by
        w.step(DT)
    assert w.alive[b] and w.base_hp == hq


def test_without_any_regiment_it_goes_to_the_castle_on_foot():
    w = field(waves=10)
    w.boss_waves = {10: (DRAGON,)}
    b, k = arrive(w, w.bx + 700, w.by)
    hq = w.base_hp
    run(w, 12)
    assert w.phase == sim.PHASE_WAVE and k.phase == "ground" and w.alive[b] and w.base_hp < hq     # il assiège
    squad(w, w.bx + 500, w.by, SWORD)
    k.t = 0.0
    run(w, 0.5)
    assert k.phase == "air"                                                 # des soldats : il repart


def test_its_number_is_reused_without_its_wings():
    w = field()
    squad(w, X, Y, SWORD)
    b, _ = arrive(w)
    assert w.u_air[b]
    w.alive[b] = False
    w.alive[:b] |= False
    for _ in range(40):
        w._spawn_monsters(50, [sim.RAT] * 50)
        if w.alive[b]:
            break
    assert w.alive[b] and w.kind[b] == sim.RAT and not w.u_air[b] and not w.u_fly[b]
    w.step(DT)
    assert not w.dragons.list and w.dragons.state() == []


def test_wave_twenty_is_the_dragon_and_the_messages_are_json():
    d = sim.draw_bosses(np.random.default_rng(3))
    assert d[20] == (DRAGON,)
    w = field()
    squad(w, X, Y, SWORD)
    arrive(w)
    json.dumps(w.game_state())
    json.dumps(w.fx_out)
    (sheet,) = [s for s in bestiary(w.ks) if s["kind"] == DRAGON]
    assert [a["when"] for a in sheet["attacks"]] == ["en vol", "au sol", "au sol"]
