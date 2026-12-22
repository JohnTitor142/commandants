"""Basile l'Herboriste : graine qui rebondit, givre qui immobilise, sève de géant, halo à réserve de dégâts, talents."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.content.heroes import HEROES
from app.content.heroes import basile as bs
from app.content.talents import validate
from app.sim import MOTHER, ORC, RAT, REG_LINE, SWORD, World
from tests.test_hero import DT, hero_unit, kill_hero, put_hero, quiet, run

SEED, FROST, GIANT, HALO = range(4)
X, Y = 2400.0, 1600.0
R = bs.BASILE_SPELLS[SEED].radius
STEP = R * bs.SEED_STEP


def world(clear: bool = True) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "basile")
    if clear:
        w.alive[(w.team == 0) & (w.reg != w.hero_reg[0])] = False
    put_hero(w, 0, X, Y)
    w.heroes[0].mana = 999
    return w


def mob(w: World, x: float, y: float, kind: int = ORC, hp: float = 1e5) -> int:
    u = w._spawn(1, kind, x, y)
    w.hp[u] = hp
    return u


def still(w: World, *units: int) -> None:
    """Monstres qui ne bougent ni ne frappent (sans passer par l'immobilisation testée ici)."""
    for u in units:
        w.slow[u], w.slow_t[u] = 0.0, 99.0


def lost(w: World, u: int, hp: float = 1e5) -> float:
    return hp - float(w.hp[u])


def level(w: World, n: int) -> None:
    w.heroes[0].level = n
    w.heroes[0].refresh()
    w.heroes[0].mana = 999


def fx(w: World, name: str) -> list[dict]:
    return [f for f in w.fx_out if f["spell"] == name]


def test_registered_with_four_spells_and_a_valid_tree():
    d = HEROES["basile"]
    assert [s.id for s in d.spells] == ["basile_ember", "basile_frost", "basile_giant", "basile_prism"]
    assert validate(d.talents, {s.id for s in d.spells}) == []
    assert sum(n.ranks for n in d.talents) > 20


# ---- graine de braise
def test_the_seed_explodes_three_times_in_a_straight_line():
    w = world()
    on = [mob(w, X + 200 + STEP * i, Y) for i in range(4)]
    aside = mob(w, X + 200, Y + R + 15)
    still(w, *on, aside)
    assert w.cast(0, SEED, X + 200, Y)
    run(w, 200 / bs.SEED_SPEED - 0.1)
    assert lost(w, on[0]) == 0                                # elle vole encore
    run(w, 2)
    hit = bs.SEED_HIT[0]
    assert [lost(w, u) for u in on] == pytest.approx([hit, hit, hit, 0])
    assert lost(w, aside) == 0
    assert len(fx(w, "basile_burst")) == 3 and len(fx(w, "basile_seed")[0]["hops"]) == 3


def test_each_rank_of_ricochet_adds_an_impact():
    w = world()
    w.heroes[0].ranks[bs.HOP_TALENT] = 2
    w.cast(0, SEED, X + 200, Y)
    run(w, 3)
    assert len(fx(w, "basile_burst")) == 5


def test_a_seed_in_flight_still_explodes_when_he_dies_and_stays_on_the_map():
    w = world()
    put_hero(w, 0, w.w - 60, Y)
    w.cast(0, SEED, w.w - 5, Y)
    kill_hero(w, 0)
    run(w, 2)
    assert [f["x"] for f in fx(w, "basile_burst")] == [w.w - 5]   # les rebonds hors de la carte sont perdus


# ---- souffle de givre
def test_frost_stops_monsters_in_the_cone_only():
    w = world()
    ahead, side, behind = mob(w, X + 150, Y), mob(w, X + 100, Y + 120), mob(w, X - 100, Y)
    far = mob(w, X + 260, Y)
    w.cast(0, FROST, X + 50, Y)
    at = w.x.copy(), w.y.copy()
    run(w, bs.FROST_TIME - 0.2)
    moved = np.hypot(w.x - at[0], w.y - at[1])
    assert moved[ahead] == 0 and min(moved[side], moved[behind], moved[far]) > 5
    assert fx(w, "basile_frost_cone")[0]["ids"] == [ahead]
    run(w, 1.0)
    assert math.hypot(w.x[ahead] - at[0][ahead], w.y[ahead] - at[1][ahead]) > 5


def test_a_frozen_monster_does_not_hit_and_the_crowd_does_not_push_it():
    w = world()
    u = hero_unit(w, 0)
    foe = mob(w, X + 24, Y)
    crowd = [mob(w, X + 34 + 3 * i, Y + 4) for i in range(6)]
    w.freeze_units(np.array([foe]), 2.0, 0.5)
    w.slow[crowd], w.slow_t[crowd] = 0.0, 99.0
    hp = float(w.hp[u])
    run(w, 1.0)
    assert (w.x[foe], w.y[foe]) == (X + 24, Y) and w.hp[u] >= hp
    w.alive[crowd] = False
    run(w, 2.0)
    assert w.hp[u] < hp                                       # dégelé, il frappe de nouveau


def test_frozen_monsters_spare_buildings():
    w = quiet()
    b = int(np.flatnonzero(w.b_type >= 0)[0])
    foe = mob(w, float(w.b_x[b]) + 20, float(w.b_y[b]))
    w.alive[w.team == 0] = False
    w._update_ai = lambda: None                               # personne ne revient : le bâtiment est seul
    w._update_heroes = lambda dt: None
    w.freeze_units(np.array([foe]), 1.0, 0.5)
    hp = float(w.b_hp[b])
    run(w, 0.8)
    assert w.b_hp[b] == hp
    run(w, 0.8)
    assert w.b_hp[b] < hp


def test_a_boss_is_slowed_not_frozen():
    w = world()
    boss = mob(w, X + 150, Y, MOTHER)
    w.cast(0, FROST, X + 50, Y)
    assert w.ice_t[boss] == 0 and w.slow[boss] == bs.FROST_BOSS
    assert fx(w, "basile_frost_cone")[0]["ids"] == []


def test_freeze_and_slow_do_not_extend_each_other():
    w = world()
    a, b = mob(w, X + 300, Y), mob(w, X + 400, Y)
    w.slow_units(np.array([a]), 0.5, 5)
    w.freeze_units(np.array([a]), 1, 0.5)
    w.freeze_units(np.array([b]), 1, 0.5)
    w.slow_units(np.array([b]), 0.5, 5)
    run(w, 1.2)
    assert max(w.ice_t[a], w.ice_t[b]) <= 0 and w.slow[a] == w.slow[b] == 0.5
    c = w._spawn(1, ORC, 10, 10)
    w.freeze_units(np.array([c]), 9, 0.5)
    w.alive[c] = False
    assert w._spawn(1, ORC, 10, 10) != c or w.ice_t[c] == 0   # une unité neuve n'hérite pas du gel


def test_the_line_does_not_push_a_frozen_monster():
    """Un régiment avance à travers des monstres gelés : ils sont frappés sur place, sans glisser devant le mur."""
    w = quiet()
    w._update_ai = lambda: None
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == SWORD) & (w.reg_state == REG_LINE))[0])
    cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
    foes = np.array([mob(w, cx + 60, cy + 20 * i) for i in range(-2, 3)])
    w.freeze_units(foes, 6.0, 0.5)
    at = w.x[foes].copy(), w.y[foes].copy()
    w.order_line(0, [r], cx + 80, cy, cx + 80, cy)
    run(w, 5.0)
    assert (w.x[foes] == at[0]).all() and (w.y[foes] == at[1]).all() and (w.hp[foes] < 1e5).any()


def test_a_new_monster_does_not_inherit_the_frost_of_a_dead_one():
    w = world()
    old = np.array([mob(w, X + 300 + i, Y) for i in range(5)])
    w.freeze_units(old, 9.0, 0.5)
    w.slow_units(old, 0.3, 9.0)
    w.alive[old] = False
    w._spawn_monsters(5)
    new = np.flatnonzero(w.alive & (w.team == 1))
    assert set(new) & set(old)
    assert (w.ice_t[new] == 0).all() and (w.slow[new] == 1).all() and (w.slow_m[new] == 1).all()


# ---- sève de géant
def test_giant_doubles_hp_then_gives_back_the_same_share():
    w = world()
    h, u = w.heroes[0], hero_unit(w, 0)
    top = h.hp_max
    w.hp[u] = top * 0.6
    w.cast(0, GIANT)
    assert h.hp_max == 2 * top and w.hp[u] == pytest.approx(1.2 * top)
    run(w, bs.GIANT_TIME - 0.2)
    assert h.hp_max == 2 * top
    w.hp[u] = top                                             # la moitié de ses PV de géant
    run(w, 0.4)
    assert h.hp_max == top and w.hp[u] == pytest.approx(top / 2, rel=0.02)


def test_giant_survives_a_level_up_and_a_talent():
    w = world()
    h, u = w.heroes[0], hero_unit(w, 0)
    w.cast(0, GIANT)
    w.grant_xp(0, 400)
    assert h.level == 4 and w.learn_talent(0, "robuste")
    run(w, bs.GIANT_TIME + 0.2)
    normal = (900 + 58 * 3) * 1.08
    assert h.hp_max == pytest.approx(normal) and w.hp[u] <= h.hp_max + 1e-6


def test_giant_widens_the_two_first_spells():
    w = world()
    w.cast(0, GIANT)
    wide = R * bs.GIANT_ZONE
    a, b = mob(w, X + 200, Y + wide - 5), mob(w, X + 330, Y)
    still(w, a, b)
    w.cast(0, FROST, X + 50, Y)
    assert w.ice_t[b] > 0                                  # 330 px : hors du cône ordinaire (240)
    w.cast(0, SEED, X + 200, Y)
    run(w, 0.6)
    assert lost(w, a) == pytest.approx(bs.SEED_HIT[0] * bs.GIANT_HIT)


def test_death_ends_the_giant_and_the_halo():
    w = world()
    level(w, 6)
    top = w.heroes[0].hp_max
    w.cast(0, GIANT)
    w.cast(0, HALO)
    kill_hero(w, 0)
    run(w, DT * 2)
    m = w.heroes[0].mechanic
    assert m.giant == m.halo == 0 and w.heroes[0].hp_max == top
    w._place_hero(0)
    assert w.reg_state[w.hero_reg[0]] == REG_LINE and w.hp[hero_unit(w, 0)] == top


# ---- halo prismatique
def test_halo_hurts_on_contact_for_fifteen_seconds():
    w = world()
    level(w, 6)
    near, far = mob(w, X + 40, Y), mob(w, X + 200, Y)
    still(w, near, far)
    w.u_mute[hero_unit(w, 0)] = True                          # sans ses coups ordinaires
    assert w.cast(0, HALO)
    run(w, bs.HALO_TIME + 1)
    ticks = bs.HALO_TIME / bs.HALO_EVERY
    assert lost(w, near) == pytest.approx(ticks * bs.at(bs.HALO_HIT, 6)) and lost(w, far) == 0
    assert fx(w, "basile_halo_end")[0]["spent"] == 0


def test_halo_stops_when_its_budget_is_spent():
    w = world()
    level(w, 6)
    foes = [mob(w, X + 30 * math.cos(a), Y + 30 * math.sin(a)) for a in np.linspace(0, 6, 40)]
    still(w, *foes)
    w.u_mute[hero_unit(w, 0)] = True
    w.cast(0, HALO)
    run(w, bs.HALO_TIME)
    assert sum(lost(w, u) for u in foes) == pytest.approx(bs.at(bs.HALO_BUDGET, 6))
    assert fx(w, "basile_halo_end")[0]["spent"] == 1


def test_halo_only_pays_for_real_damage():
    """Un rat à 10 PV coûte 10 à la réserve, pas un contact entier ; l'or et l'XP vont au commandant."""
    w = world()
    level(w, 6)
    for i in range(5):
        still(w, mob(w, X + 20 + i, Y + 20, RAT, 10.0))
    w.u_mute[hero_unit(w, 0)] = True
    gold = w.gold[0]
    w.cast(0, HALO)
    run(w, bs.HALO_EVERY + 2 * DT)
    m = w.heroes[0].mechanic
    assert m.budget_max - m.budget == pytest.approx(50) and w.gold[0] >= gold + 5
    assert not (w.alive & (w.team == 1)).any()


def test_he_is_invulnerable_only_while_the_halo_shines():
    w = world()
    level(w, 6)
    u = hero_unit(w, 0)
    foes = [mob(w, X + 24, Y), mob(w, X - 24, Y)]
    still_hp = float(w.hp[u])
    w.cast(0, HALO)
    run(w, 1.0)
    assert (w.anim[foes] == 2).any()                          # ils le frappent bien
    w.aoe_dmg[u] = 1e6                                        # attaque de zone d'un boss
    w.hit_unit(1, u, 1e6)                                     # sort
    run(w, 1.0)
    assert w.alive[u] and w.hp[u] >= still_hp
    w.heroes[0].mechanic.budget = 0.0                         # réserve vide : fin de l'invulnérabilité
    run(w, 2 * DT)
    assert not w.u_safe[u]
    hp = float(w.hp[u])
    run(w, 1.0)
    assert w.hp[u] < hp


def test_he_comes_back_vulnerable():
    w = world()
    level(w, 6)
    w.cast(0, HALO)
    kill_hero(w, 0)
    run(w, 2 * DT)
    w._place_hero(0)
    assert not w.u_safe[hero_unit(w, 0)]


def test_allies_are_never_hurt():
    w = world(clear=False)
    level(w, 6)
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == SWORD) & (w.reg_state == REG_LINE))[0])
    put_hero(w, 0, float(w.reg_cx[r]) - 50, float(w.reg_cy[r]))
    hp = w.hp[w.team == 0].copy()
    for slot in (HALO, GIANT, SEED, FROST):
        assert w.cast(0, slot, float(w.reg_cx[r]), float(w.reg_cy[r]))
    run(w, 3)
    mine = w.kind[w.team == 0] != 12
    assert (w.hp[w.team == 0][mine] >= hp[mine] - 1e-6).all()
