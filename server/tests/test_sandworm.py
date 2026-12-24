"""Ver des sables (docs/FICHES_BOSS.md § 2, content/sandworm.py) : intouchable sous terre, il sort sous les tireurs,
reste 14 s dehors, et la roche l'arrête."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.content import bossattacks as ba
from app.content import sandworm as sw
from app.content.bestiary import bestiary
from app.sim import ARCHER, HP, MOTHER, PHASE_WAVE, REG_LINE, SWORD, TICK_RATE, UNDER, WARLORD, WORM, Settings, World
from tests.test_sim import Client

DT = 1.0 / TICK_RATE
X, Y = 2000.0, 1300.0
EMERGE, ACID = ba.ATTACKS[WORM]


def field(waves: int = 20) -> World:
    w = World(Settings(monsters=0, waves=waves, lobby=False))
    w.step(DT)
    w.alive[:] = False
    for r in range(len(w.reg_state)):
        if w.reg_state[r] != sim.REG_EMPTY and not w.reg_hero[r]:
            w._free_regiment(r)
    w.b_type[:] = -1
    w.humans = dict.fromkeys(range(4), "test")
    w.hero_respawn[:] = 1e9
    w.phase, w.wave, w.wave_left = PHASE_WAVE, min(10, waves), 1
    return w


def squad(w: World, x: float, y: float, kind: int = ARCHER, n: int | None = None, owner: int = 0):
    r = w._new_regiment(owner, kind, x, y, 0.0, state=REG_LINE)
    for s in range(n or int(w.reg_cap[r])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = n or int(w.reg_cap[r])
    return r, np.flatnonzero(w.alive & (w.reg == r))


def run(w: World, secs: float) -> None:
    for _ in range(round(secs * TICK_RATE)):
        w.step(DT)


def surfaced(w: World, x: float = X, y: float = Y) -> int:
    """Un ver déjà dehors, à la place voulue."""
    b = w._spawn(1, WORM, x, y)
    s = w.worms._dive(b)
    w.worms._out(b, s)
    return b


def announced(w: World) -> list[dict]:
    return [f for f in w.fx_out if f.get("t") == "aoe"]


# --- sous terre
def test_underground_nothing_sees_it_nor_hurts_it_but_the_wave_still_counts_it():
    w = field()
    squad(w, X, Y)
    b = w._spawn(1, WORM, X + 900, Y)
    w.step(DT)
    assert w.team[b] == UNDER and w.anim[b] == sim.ANIM_ROUT
    full = w.hp[b]
    squad(w, X + 860, Y, SWORD)
    w.zone_damage(0, w.x[b], w.y[b], 200, 500.0)
    run(w, 1)
    assert w.hp[b] == full and w.nearest_monster(w.x[b], w.y[b], 50) is None
    assert w.game_state()["left"] >= 1 and w._horde()[b]
    assert w.bosses_state() == [[WORM, 100, 1]]


def test_damage_already_on_its_way_does_not_follow_it_down():
    w = field()
    squad(w, X, Y)
    b = surfaced(w, X + 300)
    w.burn_t[b], w.burn_dps[b], w.burn_by[b] = 5.0, 1000.0, 0
    w.spell_dmg[b], w.spell_by[b] = 1e6, 0
    w.worms.state[b]["t"] = 0.0
    full = w.hp[b]
    run(w, 1)
    assert w.alive[b] and w.hp[b] == full


def test_it_travels_straight_under_rocks_and_lines_at_ninety_px_per_second():
    w = field()
    r, _ = squad(w, X, Y)
    b = w._spawn(1, WORM, X + 1500, Y)
    w.ks[WORM, sim.SPEED] = 90.0
    squad(w, X + 700, Y, SWORD)
    run(w, 10)
    assert w.x[b] == pytest.approx(X + 600, abs=15) and abs(w.y[b] - Y) < 60


def test_the_client_can_follow_the_mound():
    w = field()
    squad(w, X, Y)
    c = Client()
    c.apply(w.snapshot(want_key=True)[1])
    b = w._spawn(1, WORM, X + 900, Y)
    for _ in range(20):
        w.step(DT)
        w.step(DT)
        c.apply(w.snapshot()[0])
    assert abs(c.x[b] / w.pos_scale - w.x[b]) < 1 and c.kind[b] == WORM


# --- la cible
def test_it_hunts_the_largest_ranged_regiment_first():
    w = field()
    squad(w, X, Y, SWORD)
    squad(w, X, Y + 300, ARCHER, 12)
    r, men = squad(w, X - 300, Y + 300, ARCHER, 25)
    assert w.worms.goal() == pytest.approx((w.x[men].mean(), w.y[men].mean()))


def test_without_shooters_it_takes_the_melee_and_without_soldiers_the_castle():
    w = field()
    b = w._spawn(1, WORM, w.bx + 700, w.by)
    w.ks[WORM, sim.SPEED] = 200.0
    assert w.worms.goal() is None
    _, men = squad(w, X, Y, SWORD)
    assert w.worms.goal() == pytest.approx((w.x[men].mean(), w.y[men].mean()))
    w.alive[men] = False
    w._free_regiment(int(w.reg[men[0]]))
    run(w, 4)
    assert not w.alive[b] and w.leaks == 1


@pytest.mark.parametrize("shelter", ["high", "blocked", "building"])
def test_rock_stops_it_so_it_looks_for_someone_else(shelter):
    w = field()
    _, safe = squad(w, X, Y, ARCHER, 30)
    _, other = squad(w, X, Y + 500, ARCHER, 10)
    sx, sy = float(w.x[safe].mean()), float(w.y[safe].mean())
    if shelter == "building":
        w.b_type[0], w.b_x[0], w.b_y[0] = sim.BARRACKS, sx, sy
    else:
        getattr(w, shelter)[int(sx // sim.CELL), int(sy // sim.CELL)] = True
    assert w.worms.goal() == pytest.approx((w.x[other].mean(), w.y[other].mean()))
    w.alive[other] = False                                       # plus personne à découvert : au plus près d'eux
    x, y = w.worms.goal()
    assert not w.worms.solid(x, y) and math.hypot(x - sx, y - sy) < 250


def test_a_palisade_does_not_protect():
    w = field()
    _, men = squad(w, X, Y)
    sx, sy = float(w.x[men].mean()), float(w.y[men].mean())
    w.b_type[0], w.b_x[0], w.b_y[0] = sim.PALISADE, sx, sy
    assert w.worms.goal() == pytest.approx((sx, sy))


# --- l'émergence et le temps passé dehors
def test_it_warns_five_seconds_then_bursts_out_for_half_their_life():
    w = field()
    r, men = squad(w, X, Y)
    b = w._spawn(1, WORM, X + 60, Y)
    w.ks[WORM, sim.DPS] = 0.0
    w.fx_out.clear()
    run(w, 1)
    (ann,) = announced(w)
    assert (ann["name"], ann["shape"], ann["p"], ann["dur"], ann["u"]) == ("Émergence", "circle", [130.0], 5.0, b)
    hp = w.hp[men].copy()
    run(w, 3.5)
    assert (w.hp[men] == hp).all() and w.team[b] == UNDER
    run(w, 1.5)
    assert w.team[b] == 1
    lost = (hp - w.hp[men]) / w.ks[ARCHER, HP]
    assert lost.max() == pytest.approx(ba.damage_for(0.5, 10), rel=0.02) and (lost > 0).mean() > 0.8


def test_outside_it_stays_put_spits_twice_then_dives_again():
    w = field()
    squad(w, X, Y)
    squad(w, X, Y + 700, SWORD)
    b = surfaced(w, X + 190)
    at = (w.x[b], w.y[b])
    w.fx_out.clear()
    run(w, 13.5)
    assert (w.x[b], w.y[b]) == at and w.team[b] == 1
    assert [f["name"] for f in announced(w)] == ["Jet d'acide"] * 2
    assert w.hp[b] < w.ks[WORM, HP], "les archers le touchent"
    ang = announced(w)[-1]["p"][0]
    assert abs(math.remainder(w.face[b] - ang, 2 * math.pi)) < 0.6, "tourné vers son jet"
    run(w, 1)
    assert w.team[b] == UNDER and len(announced(w)) == 2 and not [a for a in w.aoes if a["shape"] == "line"]


def test_neither_the_crowd_nor_a_push_moves_it():
    w = field()
    squad(w, X, Y)
    b = surfaced(w, X + 200)
    for i in range(60):
        w._spawn(1, sim.RAT, X + 205 + i % 8, Y + i % 5)
    at = (w.x[b], w.y[b])
    w.knock_units(X, Y, np.array([b]), 200.0)
    run(w, 2)
    assert (w.x[b], w.y[b]) == at


def test_wounded_it_stays_while_soldiers_hold_it():
    w = field()
    squad(w, X, Y, n=3)
    b = surfaced(w, X + 300)
    w.hp[b] = 0.29 * w.ks[WORM, HP]
    w.worms.state[b]["t"] = 0.0
    run(w, 1)
    assert w.team[b] == 1
    w.x[b] += 700                                                # plus personne autour : il repart en chasse
    run(w, 0.2)
    assert w.team[b] == UNDER


def test_dying_it_pays_counts_as_a_boss_and_leaves_no_state():
    w = field()
    squad(w, X, Y)
    b = surfaced(w, X + 150)
    w.hp[b] = 1.0
    gold = w.gold.sum()
    run(w, 1)
    assert not w.alive[b] and w.gold.sum() > gold + 50 and w.kills >= 1
    run(w, 0.1)
    assert not w.worms.state
    assert len(w.relics.state()["ground"]) == 2


def test_the_last_wave_is_not_won_while_it_hides():
    w = field(waves=10)
    w.boss_waves = {10: (WORM,)}
    w.wave_left = 0
    squad(w, X, Y)
    b = w._spawn(1, WORM, X + 5000, Y)
    for _ in range(int((sim.WAVE_TIMEOUT + 3) * TICK_RATE)):
        w.x[b] = X + 1500
        w.step(DT)
    assert w.team[b] == UNDER and w.phase == PHASE_WAVE


def test_once_the_army_is_gone_it_leaves_for_the_castle():
    w = field()
    b = surfaced(w, w.bx + 600, w.by)
    w.ks[WORM, sim.SPEED] = 200.0
    w.worms.state[b]["t"] = 0.0
    run(w, 4)
    assert not w.alive[b] and w.leaks == 1


def test_a_reused_number_starts_afresh():
    w = field()
    squad(w, X, Y)
    b = surfaced(w, X + 200)
    w.alive[b] = False
    run(w, 0.1)
    c = w._spawn(1, sim.RAT, X + 900, Y)
    run(w, 0.1)
    assert w.team[c] == 1 and c not in w.worms.state


# --- tirage et bestiaire
def test_the_draw_gives_the_leftovers_at_wave_fifteen():
    seen, leftovers = set(), 0
    for i in range(40):
        d = sim.draw_bosses(np.random.default_rng(i))
        seen.add(d[10])
        if d[15] != (sim.LICH,):                      # une fois sur deux, le Roi-liche seul (tests/test_lich.py)
            assert sorted((*d[5], *d[10], *d[15])) == sorted((MOTHER, sim.COLOSSUS, WARLORD, WORM))
            leftovers += 1
    assert seen == {(WARLORD,), (WORM,)} and 0 < leftovers < 40


def test_bestiary_sheet():
    w = field()
    (sheet,) = [s for s in bestiary(w.ks) if s["kind"] == WORM]
    assert sheet["boss"] and sheet["body"] is None
    assert [a["burrow"] for a in sheet["attacks"]] == [True, False]


def test_every_boss_attack_of_the_rotation_is_not_a_burrow():
    assert ba.ROTATION[WORM] == (ACID,) and sw.EMERGE is EMERGE
