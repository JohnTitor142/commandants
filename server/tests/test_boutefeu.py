"""Boutefeu : barils en croix (limite, rochers, chaîne), roulade, gel, Grand Tonnerre."""
from __future__ import annotations

import math

import pytest

from app.content.heroes import HEROES
from app.content.heroes import boutefeu as bf
from app.content.talents import validate
from app.sim import CELL, MOTHER, ORC, Settings, World
from tests.test_hero import DT, hero_unit, kill_hero, put_hero, quiet, run

KEG, ROLL, ICE, ULT = range(4)
X, Y = 2400.0, 1600.0


def bf_world(x: float = X, y: float = Y) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "boutefeu")
    w.alive[(w.team == 0) & (w.reg != w.hero_reg[0])] = False
    put_hero(w, 0, x, y)
    ready(w)
    return w


def ready(w: World, level: int = 1) -> None:
    h = w.heroes[0]
    if level != h.level:
        h.level = level
        h.refresh()
    h.mana = 999
    h.cooldowns[:] = [0.0] * len(h.cooldowns)


def learnt(h) -> None:
    """Applique les rangs de talents écrits à la main dans `h.ranks`."""
    node = h.nodes["sacoche"]
    h.level, h.points = 21, 1
    assert h.learn(node.id)


def orc(w: World, x: float, y: float, kind: int = ORC) -> int:
    u = w._spawn(1, kind, x, y)
    w.hp[u] = 1e5
    w.slow[u] = w.slow_m[u] = 1e-6                 # il attend sur place (sans être gelé)
    w.slow_t[u] = 1e6
    return u


def lost(w: World, u: int) -> float:
    return 1e5 - float(w.hp[u])


def fx(w: World, name: str) -> list[dict]:
    return [f for f in w.fx_out if f["spell"] == name]


def away(w: World) -> None:
    """Le héros s'écarte : ses coups ne faussent pas les mesures."""
    put_hero(w, 0, X - 900, Y)


def test_registered_with_four_spells_and_a_valid_tree():
    d = HEROES["boutefeu"]
    assert [s.id for s in d.spells] == ["boutefeu_keg", "boutefeu_roll", "boutefeu_frost", "boutefeu_ultimate"]
    assert validate(d.talents, {s.id for s in d.spells}) == []
    assert sum(n.ranks for n in d.talents) > 20


# ---- baril
def test_the_keg_blows_up_in_a_cross_after_its_fuse():
    w = bf_world()
    r = HEROES["boutefeu"].spells[KEG].radius
    assert w.cast(0, KEG)
    away(w)
    arms = [orc(w, X + dx * (r - 20), Y + dy * (r - 20)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    diag, far = orc(w, X + 60, Y + 60), orc(w, X + r + 60, Y)
    run(w, bf.FUSE - 0.2)
    assert all(lost(w, u) == 0 for u in arms)
    run(w, 0.4)
    assert all(lost(w, u) == pytest.approx(bf.KEG_HIT[0], rel=0.01) for u in arms)
    assert lost(w, diag) == lost(w, far) == 0


def test_the_centre_of_the_cross_is_hit_once():
    w = bf_world()
    w.cast(0, KEG)
    away(w)
    u = orc(w, X, Y)
    run(w, bf.FUSE + 0.3)
    assert lost(w, u) == pytest.approx(bf.KEG_HIT[0], rel=0.01)


def test_one_keg_at_a_time_then_up_to_five_with_talents():
    w = bf_world()
    h = w.heroes[0]
    assert w.cast(0, KEG)
    ready(w)
    assert w.cast(0, KEG) is None and h.mana == 999, "refusé sans rien payer"
    assert w.cast(0, ICE, X + 100, Y), "les autres sorts restent possibles"
    run(w, bf.FUSE + 0.2)
    ready(w)
    assert w.cast(0, KEG)
    for n, (ceinture, charrette) in enumerate(((1, 0), (2, 0), (2, 1), (2, 2)), start=2):
        h.ranks["ceinture"], h.ranks["charrette"] = ceinture, charrette
        ready(w)
        assert w.cast(0, KEG)
        ready(w)
        assert w.cast(0, KEG) is None
        assert h.mechanic.state_for_client()["kegs"] == h.mechanic.kegs_max == n


def test_rocks_stop_an_arm():
    w = bf_world()
    ox, oy, _, oh = w.map.obstacles[0]
    y = oy + oh / 2
    put_hero(w, 0, ox - 60, y)
    w.cast(0, KEG)
    run(w, bf.FUSE + 0.2)
    right, _, left, _ = fx(w, "boutefeu_blast")[0]["arms"]
    assert right <= 60 and left == HEROES["boutefeu"].spells[KEG].radius


def test_kegs_start_weak_and_grow_with_talents():
    w = bf_world()
    h = w.heroes[0]
    sp = h.spells[KEG]
    assert (sp.radius, sp.mana, sp.cooldown, h.mechanic.fuse) == (80, 30, 7, bf.FUSE)
    for t, n in (("grenaille", 3), ("ceinture", 2), ("charrette", 2), (bf.FUSE_TALENT, 3)):
        h.ranks[t] = n
    learnt(h)
    sp = h.spells[KEG]
    assert (sp.radius, sp.mana, sp.cooldown) == (170, 27, 2)
    assert h.mechanic.fuse == pytest.approx(1.9) and h.mechanic.kegs_max == 5


def test_spamming_runs_out_of_mana():
    w = bf_world(X + 900, Y)
    h = w.heroes[0]
    h.mana = h.mana_max
    for _ in range(int(90 / DT)):
        w.cast(0, KEG)
        w.cast(0, ROLL, X, Y)
        w.step(DT)
    assert h.mana < h.spells[KEG].mana + h.spells[ROLL].mana


def test_chain_reaction_only_along_the_arms():
    w = bf_world()
    w.heroes[0].ranks |= {"ceinture": 2, "grenaille": 3}
    learnt(w.heroes[0])
    for x, y in ((X, Y), (X + 150, Y), (X + 400, Y + 200)):
        put_hero(w, 0, x, y)
        ready(w)
        assert w.cast(0, KEG)
        run(w, 0.5)
    run(w, bf.FUSE - 1.5 + 0.1)
    assert [f["x"] for f in fx(w, "boutefeu_blast")] == [X, X + 150], "le 2e saute avec le 1er, 0,5 s trop tôt"
    assert w.heroes[0].mechanic.kegs == 1


def test_kegs_survive_their_owner():
    w = bf_world()
    w.cast(0, KEG)
    u = orc(w, X + 60, Y)
    kill_hero(w, 0)
    run(w, bf.FUSE + 0.2)
    assert lost(w, u) >= bf.KEG_HIT[0] * 0.99


# ---- roulade
def test_the_roll_goes_its_full_length_and_throws_monsters():
    w = bf_world()
    u = orc(w, X - 150, Y + 5)
    boss = orc(w, X - 250, Y, MOTHER)
    side = orc(w, X - 150, Y + 200)
    sp = HEROES["boutefeu"].spells[ROLL]
    assert w.cast(0, ROLL, X - 50, Y)
    assert w.cast(0, KEG) is None, "aucun sort en roulant"
    x0 = float(w.x[u])
    run(w, sp.range / bf.ROLL_SPEED + 0.5)
    h = hero_unit(w, 0)
    assert w.x[h] == pytest.approx(X - sp.range, abs=25) and abs(w.y[h] - Y) < 25
    assert math.hypot(w.x[u] - x0, w.y[u] - Y - 5) > 60
    assert abs(w.x[boss] - X + 250) < 30
    assert lost(w, u) >= bf.ROLL_HIT[0] * 0.99 and lost(w, side) == 0
    assert not w.reg_lock[w.hero_reg[0]] and not w.u_mute[h]


def test_the_roll_stops_at_a_rock():
    w = bf_world()
    ox, oy, _, oh = w.map.obstacles[0]
    y = oy + oh / 2
    put_hero(w, 0, ox - 100, y)
    w.cast(0, ROLL, ox + 200, y)
    run(w, 1.5)
    h = hero_unit(w, 0)
    assert ox - 40 < w.x[h] < ox + 1
    assert not w.blocked[int(w.x[h] // CELL), int(w.y[h] // CELL)]


def test_death_while_rolling_frees_the_hero():
    w = bf_world()
    w.cast(0, ROLL, X + 300, Y)
    run(w, 0.2)
    kill_hero(w, 0)
    assert w.heroes[0].mechanic.roll is None and not w.reg_lock[w.hero_reg[0]]


# ---- givre
def test_the_flask_freezes_for_three_seconds():
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("Alice")
    w.set_hero(0, "boutefeu")
    put_hero(w, 0, X, Y)
    ready(w)
    u = w._spawn(1, ORC, X + 200, Y)
    v = w._spawn(1, ORC, X + 204, Y)               # tassé contre l'autre : la foule ne le pousse pas non plus
    w.hp[[u, v]] = 1e5
    assert w.cast(0, ICE, X + 200, Y)
    run(w, bf.ICE_FUSE + 2 * DT)
    assert w.slow[u] == 0
    p = [(float(w.x[k]), float(w.y[k])) for k in (u, v)]
    run(w, bf.ICE_TIME - 0.3)
    assert [(float(w.x[k]), float(w.y[k])) for k in (u, v)] == p
    run(w, 0.5)
    assert w.slow[u] == 1.0
    run(w, 0.5)
    assert (float(w.x[u]), float(w.y[u])) != p[0]


def test_a_boss_is_only_slowed_and_a_longer_slow_outlives_the_ice():
    w = bf_world()
    boss, u = w._spawn(1, MOTHER, X + 200, Y), w._spawn(1, ORC, X + 230, Y)
    w.slow_units([u], 0.5, 6.0)
    w.cast(0, ICE, X + 200, Y)
    run(w, bf.ICE_FUSE + 2 * DT)
    assert w.slow[boss] == bf.BOSS_SLOW and w.slow[u] == 0
    run(w, bf.ICE_TIME + 0.1)
    assert w.slow[boss] == 1.0 and w.slow[u] == 0.5, "dégelé, mais encore ralenti par l'autre sort"


# ---- ultime
def test_the_bomb_is_planted_then_hits_hardest_at_its_centre_and_sets_off_kegs():
    w = bf_world()
    assert w.cast(0, ULT) is None, "niveau 6"
    ready(w, 6)
    r = w.heroes[0].spells[ULT].radius
    assert w.cast(0, ULT)
    h = hero_unit(w, 0)
    assert w.cast(0, ICE, X + 100, Y) is None and w.u_mute[h], "ni sort ni coup pendant la pose"
    run(w, bf.PLANT_TIME - 0.2)
    assert not w.heroes[0].mechanic.bombs
    run(w, 0.3)
    assert w.heroes[0].mechanic.plant is None and not w.u_mute[h]
    run(w, bf.BOOM_FUSE - 1.0)
    ready(w, 6)
    put_hero(w, 0, X - 100, Y + 150)
    assert w.cast(0, KEG)
    away(w)
    mid, edge, out = orc(w, X, Y), orc(w, X, Y - r + 10), orc(w, X, Y - r - 60)
    run(w, 0.7)
    assert lost(w, mid) == 0
    run(w, 0.5)
    full = bf.at(bf.BOOM_HIT, 6)
    assert lost(w, mid) == pytest.approx(full, rel=0.02)
    assert full * bf.BOOM_EDGE * 0.95 < lost(w, edge) < full * 0.5
    assert lost(w, out) == 0
    assert len(fx(w, "boutefeu_boom")) == len(fx(w, "boutefeu_blast")) == 1


def test_moving_cancels_the_planting_and_gives_the_mana_back():
    w = bf_world()
    ready(w, 6)
    h = w.heroes[0]
    h.mana = h.mana_max
    w.cast(0, ULT)
    run(w, 2.0)
    w.order_line(0, [int(w.hero_reg[0])], X + 300, Y, X + 300, Y)
    run(w, 0.2)
    assert h.mechanic.plant is None and not h.mechanic.bombs and len(fx(w, "boutefeu_abort")) == 1
    assert h.mana == h.mana_max and h.cooldowns[ULT] <= bf.PLANT_RETRY
    run(w, 1.0)
    assert w.x[hero_unit(w, 0)] > X + 40 and not w.u_mute[hero_unit(w, 0)]


def test_dying_while_planting_loses_the_bomb():
    w = bf_world()
    ready(w, 6)
    w.cast(0, ULT)
    run(w, 1.0)
    kill_hero(w, 0)
    run(w, 6.0)
    m = w.heroes[0].mechanic
    assert m.plant is None and not m.bombs and w.heroes[0].cooldowns[ULT] > 50
