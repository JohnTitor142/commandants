"""Drake : vol (terrain, troupes bousculées), boule de feu, cri, envol, artillerie volcanique, talents spéciaux."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.content.heroes import HEROES
from app.content.heroes import drake as dk
from app.content.stats import Stat
from app.content.talents import validate
from app.sim import CELL, HP, KIND_STATS, MOTHER, ORC, OWNERS, REG_LINE, SPEED, SWORD, Settings, World
from tests.test_hero import DT, hero_unit, kill_hero, put_hero, quiet, run

FIRE, ROAR, FLIGHT, ULT = range(4)
X, Y = 2400.0, 1600.0


def drake_world(x: float = X, y: float = Y, clear: bool = True) -> World:
    """Le Drake du joueur 0 en (x, y). `clear` : plus aucune autre troupe sur la carte."""
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "drake")
    if clear:
        w.alive[(w.team == 0) & (w.reg != w.hero_reg[0])] = False
    put_hero(w, 0, x, y)
    w.heroes[0].mana = 999
    return w


def orc(w: World, x: float, y: float, kind: int = ORC) -> int:
    u = w._spawn(1, kind, x, y)
    w.hp[u] = 1e5
    return u


def mech(w: World) -> dk.DrakeMechanic:
    return w.heroes[0].mechanic


def lost(w: World, u: int) -> float:
    return 1e5 - float(w.hp[u])


def level(w: World, n: int) -> None:
    h = w.heroes[0]
    h.level = n
    h.refresh()
    h.mana = 999


def fx(w: World, name: str) -> list[dict]:
    return [f for f in w.fx_out if f["spell"] == name]


def test_registered_with_four_spells_and_a_valid_tree():
    d = HEROES["drake"]
    assert d.flies and not any(h.flies for h in HEROES.values() if h is not d)
    assert [s.id for s in d.spells] == ["drake_fire", "drake_roar", "drake_soar", "drake_ultimate"]
    assert validate(d.talents, {s.id for s in d.spells}) == []
    assert sum(n.ranks for n in d.talents) > 20              # il faut choisir


# ---- vol
def test_it_flies_straight_over_rocks():
    w = drake_world()
    ox, oy, ow, oh = w.map.obstacles[0]
    y = oy + oh / 2
    put_hero(w, 0, ox - 60, y)
    r, u = int(w.hero_reg[0]), hero_unit(w, 0)
    w.order_line(0, [r], ox + ow + 60, y, ox + ow + 60, y)
    assert w.reg_path[r] == []
    over = False
    for _ in range(int((ow + 200) / 60 / DT)):
        w.step(DT)
        over |= bool(w.blocked[int(w.x[u] // CELL), int(w.y[u] // CELL)])
        assert abs(w.y[u] - y) < 2
    assert over and abs(w.x[u] - (ox + ow + 60)) < 3


def test_leaving_the_drake_makes_the_hero_walk_again():
    w = drake_world()
    assert w.set_hero(0, "socle")
    u = hero_unit(w, 0)
    assert not w.u_fly[u] and not w.reg_fly[w.hero_reg[0]] and w.u_reach[u] == 0


def test_flying_over_a_regiment_ruffles_it_a_little_then_it_reforms():
    w = drake_world(clear=False)
    r = next(i for i in range(8) if w.reg_kind[i] == SWORD and w.reg_owner[i] == 0)
    run(w, 2)
    s = np.flatnonzero(w.alive & (w.reg == r))
    x0, y0 = w.x[s].copy(), w.y[s].copy()
    cx, cy = float(x0.mean()), float(y0.mean())
    put_hero(w, 0, cx - 150, cy)
    w.order_line(0, [int(w.hero_reg[0])], cx + 200, cy, cx + 200, cy)
    worst = 0.0
    for _ in range(int(8 / DT)):
        w.step(DT)
        worst = max(worst, float(np.hypot(w.x[s] - x0, w.y[s] - y0).max()))
    assert 8 < worst < 40                                     # désorganisé, mais un peu seulement
    assert w.x[hero_unit(w, 0)] > cx + 150                    # et rien ne l'a retenu
    run(w, 4)
    assert float(np.hypot(w.x[s] - x0, w.y[s] - y0).max()) < 6
    assert w.reg_state[r] == REG_LINE


def test_the_horde_does_not_chase_a_drake_above_a_rock():
    w = drake_world()
    ox, oy, ow, oh = w.map.obstacles[0]
    u = hero_unit(w, 0)
    assert list(w._lure(np.array([u]))) == [u]
    put_hero(w, 0, ox + ow / 2, oy + oh / 2)
    assert len(w._lure(np.array([u]))) == 0


def test_its_claws_reach_further_than_a_man():
    w = drake_world()
    m = orc(w, X + 50, Y)
    w.step(DT)
    assert lost(w, m) == pytest.approx(w.heroes[0].stat(Stat.ATTACK) * DT, rel=0.01)


# ---- boule de feu
def test_fireball_hits_once_then_the_ground_burns_five_seconds():
    w = drake_world()
    on, off = orc(w, X + 200, Y), orc(w, X + 200, Y + 120)
    late = orc(w, X + 300, Y + 400)                           # entre dans le feu plus tard
    for u in (on, off, late):
        w.slow[u], w.slow_t[u] = 0.0, 99.0                    # immobiles
    assert w.cast(0, FIRE, X + 400, Y)
    run(w, 0.7)
    base = dk.FIRE_HIT[0]
    assert base < lost(w, on) < base + dk.FIRE_DPS[0]
    w.y[late] = Y
    run(w, 6)
    travel = 400 / dk.FIRE_SPEED
    assert lost(w, on) == pytest.approx(base + dk.FIRE_DPS[0] * (dk.FIRE_TIME + travel / 2), rel=0.1)
    assert 0 < lost(w, late) < dk.FIRE_DPS[0] * dk.FIRE_TIME + 1   # le sol seulement, pas la boule
    assert lost(w, off) == 0
    before = lost(w, on)
    run(w, 1)
    assert lost(w, on) == before and mech(w).fires == []


def test_fire_kills_pay_the_drake_owner():
    w = drake_world()
    m = orc(w, X + 200, Y)
    w.hp[m] = 5
    gold = w.gold[0]
    w.cast(0, FIRE, X + 400, Y)
    run(w, 1)
    assert w.kills == 1 and w.gold[0] > gold and w.heroes[0].xp > 0


# ---- cri
def test_roar_halves_walk_and_attack_of_every_monster_around():
    def walk(cry: bool) -> float:
        w = drake_world()
        m = orc(w, X + 250, Y)
        if cry:
            assert w.cast(0, ROAR)
        w.step(DT)
        return math.hypot(w.vx[m], w.vy[m])

    assert walk(True) == pytest.approx(walk(False) * dk.CRY_SLOW)

    def bite(cry: bool) -> float:
        w = drake_world()
        orc(w, X + 20, Y)
        if cry:
            assert w.cast(0, ROAR)
        u = hero_unit(w, 0)
        hp = w.hp[u] = 500.0
        w.step(DT)
        regen = w.heroes[0].stat(Stat.HP_REGEN) * DT
        return hp + regen - float(w.hp[u])

    assert bite(True) == pytest.approx(bite(False) * dk.CRY_SLOW) and bite(False) > 0


def test_roar_wears_off_and_does_not_burn_without_the_talent():
    w = drake_world()
    near, far = orc(w, X + 200, Y), orc(w, X + 400, Y)
    w.cast(0, ROAR)
    assert w.slow[near] == dk.CRY_SLOW and w.slow[far] == 1
    w.x[near] = X + 2000
    run(w, dk.CRY_TIME + 0.2)
    assert w.slow[near] == 1 and lost(w, near) == 0


def test_the_ember_talent_sets_monsters_on_fire_wherever_they_go():
    w = drake_world()
    h = w.heroes[0]
    level(w, 5)
    h.points = 2
    assert w.learn_talent(0, "poumons") and w.learn_talent(0, dk.EMBER_TALENT)
    m = orc(w, X + 200, Y)
    assert w.cast(0, ROAR)
    w.x[m] = X + 2000
    run(w, dk.EMBER_TIME + 1)
    assert lost(w, m) == pytest.approx(dk.at(dk.EMBER_DPS, 5) * dk.EMBER_TIME, rel=0.02)


def test_a_new_unit_never_inherits_the_state_of_a_dead_one():
    w = drake_world()
    m = orc(w, X + 200, Y)
    w.slow_units(np.array([m]), 0.5, 9)
    w.ignite_units(0, np.array([m]), 10, 9)
    w.knock_units(X, Y, np.array([m]), 90)
    w.alive[m] = False
    assert orc(w, X + 200, Y) == m
    assert w.slow[m] == 1 and w.burn_t[m] == 0 and w.kb_t[m] == 0


# ---- envol
def test_flight_is_fast_untouchable_and_lands_with_a_crash():
    w = drake_world()
    u = hero_unit(w, 0)
    biter = orc(w, X + 15, Y)
    near, boss = orc(w, X + 660, Y), orc(w, X + 600, Y + 60, MOTHER)
    w.slow[boss], w.slow_t[boss] = 0.0, 99.0
    assert w.cast(0, FLIGHT, X + 600, Y)
    assert w.u_air[u] and w.cast(0, ROAR) is None             # pas d'autre sort en l'air
    hp = float(w.hp[u])
    bx = float(w.x[boss])
    run(w, 600 / dk.FLY_SPEED - 0.2)
    assert w.x[u] > X + 450 and w.hp[u] >= hp and lost(w, near) == 0
    x_near = float(w.x[near])
    run(w, 0.3)
    assert abs(w.x[u] - (X + 600)) < 1 and not w.u_air[u]
    assert lost(w, near) >= dk.LAND_HIT[0] and lost(w, boss) >= dk.LAND_HIT[0] and lost(w, biter) < 50
    run(w, 0.4)
    assert w.x[near] - x_near > 40                            # projeté
    assert abs(w.x[boss] - bx) < 5                            # pas un boss
    assert fx(w, "drake_flight") and fx(w, "drake_land")


def test_it_may_land_on_a_rock_and_leave_again():
    w = drake_world()
    ox, oy, ow, oh = w.map.obstacles[0]
    put_hero(w, 0, ox - 100, oy + oh / 2)
    assert w.cast(0, FLIGHT, ox + ow / 2, oy + oh / 2)
    run(w, 2)
    u, r = hero_unit(w, 0), int(w.hero_reg[0])
    assert w.blocked[int(w.x[u] // CELL), int(w.y[u] // CELL)]
    w.order_line(0, [r], ox - 100, oy + oh / 2, ox - 100, oy + oh / 2)
    run(w, (ow / 2 + 100) / 60 + 1)
    assert abs(w.x[u] - (ox - 100)) < 3


def test_an_order_given_in_the_air_is_obeyed_after_landing():
    w = drake_world()
    r, u = int(w.hero_reg[0]), hero_unit(w, 0)
    w.cast(0, FLIGHT, X + 400, Y)
    run(w, 0.3)
    w.order_line(0, [r], X + 400, Y + 200, X + 400, Y + 200)
    run(w, 6)
    assert abs(w.x[u] - (X + 400)) < 3 and abs(w.y[u] - (Y + 200)) < 3


# ---- artillerie volcanique
def ult_world() -> World:
    w = drake_world()
    level(w, 6)
    assert w.cast(0, ULT, X + 500, Y)
    return w


def test_the_ultimate_needs_level_six():
    assert drake_world().cast(0, ULT, X + 500, Y) is None


def test_the_drake_is_nailed_down_while_it_breathes_then_obeys():
    w = ult_world()
    r, u = int(w.hero_reg[0]), hero_unit(w, 0)
    w.order_line(0, [r], X, Y + 300, X, Y + 300)
    m = orc(w, X + 40, Y)
    run(w, dk.BREATH_TIME - 0.1)
    assert w.y[u] == Y and w.x[u] == X and lost(w, m) == 0
    assert w.cast(0, ROAR) is None
    assert not fx(w, "drake_meteor")
    run(w, 1)
    assert w.y[u] > Y + 20


def test_meteors_fall_at_random_in_the_zone_for_fifteen_seconds():
    w = ult_world()
    ring = [orc(w, X + 500 + dx, Y + dy) for dx in (-150, 0, 150) for dy in (-150, 0, 150)]
    for u in ring:
        w.slow[u], w.slow_t[u] = 0.0, 99.0
    run(w, dk.BREATH_TIME + dk.RAIN_TIME - 1)
    assert mech(w).blocks_cast() is False and mech(w).rains
    run(w, 2.5)
    pts = [(f["x"], f["y"]) for f in fx(w, "drake_meteor")]
    assert len(pts) == dk.METEORS and len(set(pts)) > dk.METEORS * 0.9
    r = w.heroes[0].spells[ULT].radius
    assert all(math.hypot(x - X - 500, y - Y) <= r + 1 for x, y in pts)
    one = dk.at(dk.METEOR_HIT, 6)
    got = [lost(w, u) / one for u in ring]
    assert all(abs(g - round(g)) < 1e-6 for g in got) and 1 < np.mean(got) < 5
    assert not mech(w).rains and not mech(w).falling


def test_killed_while_breathing_nothing_falls_killed_after_it_still_rains():
    w = ult_world()
    run(w, 1)
    kill_hero(w, 0)
    run(w, 5)
    assert not fx(w, "drake_meteor") and not w.reg_lock[w.hero_reg[0]]
    w = ult_world()
    run(w, dk.BREATH_TIME + 1)
    n = len(fx(w, "drake_meteor"))
    kill_hero(w, 0)
    run(w, 5)
    assert len(fx(w, "drake_meteor")) > n > 0


def test_the_lava_talent_leaves_fires():
    w = drake_world()
    level(w, 17)
    w.heroes[0].ranks[dk.LAVA_TALENT] = 1
    w.cast(0, ULT, X + 500, Y)
    run(w, dk.BREATH_TIME + 3)
    assert mech(w).fires


def test_same_seed_same_meteors_and_other_heroes_see_no_change():
    a, b = ult_world(), ult_world()
    for w in (a, b):
        run(w, 6)
    assert fx(a, "drake_meteor") == fx(b, "drake_meteor")
    w = quiet()
    assert not w.u_fly.any() and not w.u_reach.any() and not w.reg_fly[: OWNERS].any()
    assert KIND_STATS[ORC, SPEED] == w.ks[ORC, SPEED] and w.ks[ORC, HP] > 0


# ---- endurance de vol au-dessus des obstacles
def test_wings_tire_over_an_obstacle_then_it_glides_to_the_nearest_ground():
    w = drake_world()
    ox, oy, ow, oh = w.map.obstacles[0]
    x, y = ox + ow * 0.3, oy + oh / 2                          # plus près du bord gauche
    u, r = put_hero(w, 0, x, y), int(w.hero_reg[0])
    run(w, dk.WING_TIME - 0.5)
    assert (w.x[u], w.y[u]) == (pytest.approx(x, abs=2), pytest.approx(y, abs=2))
    st = mech(w).state_for_client()
    assert 0.3 < st["wing"] < 0.7 and st["wing_rate"] == -1
    run(w, 1.7)
    assert not w.over_perch(w.x[u], w.y[u]) and not mech(w).blocks_cast() and not w.reg_lock[r]
    best = min(math.hypot((i + .5) * CELL - x, (j + .5) * CELL - y) for i, j in np.argwhere(~w.perch))
    assert math.hypot(w.x[u] - x, w.y[u] - y) < best + 1.5 * CELL
    assert fx(w, "drake_flight")[-1]["low"] == 1 and not fx(w, "drake_land")
    assert any("souffle" in m.get("text", "") for o, m in w.private_out if o == 0)
    run(w, dk.WING_TIME + 1)
    assert mech(w).stamina == dk.WING_TIME                    # reposé, et resté dehors
    assert not w.over_perch(w.x[u], w.y[u])


def test_wings_cross_every_map_obstacle_by_its_short_side():
    from app.content.maps import catalog, load
    walk = 95 * 0.8 * 0.95                                    # allure par défaut en ligne (troop_speed 0,8)
    for m in catalog():
        for _, _, ow, oh in load(m["id"]).obstacles:
            assert min(ow, oh) / walk < dk.WING_TIME


def test_the_breath_ends_before_a_tired_drake_glides():
    w = drake_world()
    level(w, 6)
    ox, oy, ow, oh = w.map.obstacles[0]
    put_hero(w, 0, ox + ow / 2, oy + oh / 2)
    mech(w).stamina = 0.5
    assert w.cast(0, ULT, ox + ow / 2 + 300, oy + oh / 2)
    run(w, 2)
    assert mech(w).breathing and mech(w).flight is None and mech(w).stamina == 0
    run(w, 1.2)
    assert mech(w).flight is not None and w.reg_lock[w.hero_reg[0]]


def test_ground_the_horde_cannot_reach_tires_the_wings_too():
    w = World(Settings(waves=0, monsters=0, map="grand-carrefour"))
    assert w.over_perch(600, 3200) and not w.blocked[600 // CELL, 3200 // CELL]     # derrière le mur de l'ouest
    assert not w.over_perch(w.bx + 300, w.by)


def test_death_restores_the_wings():
    w = drake_world()
    mech(w).stamina = 1.0
    kill_hero(w, 0)
    w.step(DT)
    assert mech(w).stamina == dk.WING_TIME


# ---- plateaux
@pytest.mark.parametrize("wing", [True, False])
def test_it_flies_straight_over_a_plateau(monkeypatch, wing):
    """Les falaises guident les troupes à pied vers la rampe ; le dragon, lui, passe tout droit au-dessus."""
    from app import sim
    from tests.test_plateaus import SPEC, parse

    m = parse("essai", SPEC)                                  # plateau de 2 560 à 3 200, rampe à l'EST seulement
    monkeypatch.setattr(sim, "load_map", lambda _id: m)
    w = drake_world(2450, 1536)
    if not wing:                                              # témoin : le même héros à pied doit faire le tour
        w.heroes[0].defn = sim.HEROES["socle"]
        w._apply_hero_stats(0)
    r, u = int(w.hero_reg[0]), hero_unit(w, 0)
    w.order_line(0, [r], 2880, 1536, 2880, 1536)
    far = 0.0
    for _ in range(int(9 / DT)):
        w.step(DT)
        far = max(far, abs(float(w.y[u]) - 1536))
    assert (far < 3 and abs(w.x[u] - 2880) < 5) == wing
