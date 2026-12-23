"""Clans des steppes (23/12/2026, docs/FICHES_FACTIONS.md § 5) : élan, tir parthe, ordre Harceler, appât, lasso…"""
import math

import numpy as np
import pytest

from app import sim
from app.content.factions import steppes as st
from app.content.units import KIND_SIZE, KITE, UNITS
from app.models import client_msg

DT = 1.0 / sim.TICK_RATE
SHOOTERS = (sim.HUNTER, sim.HORSEARCHER, sim.WINDSHAMAN, sim.LASSO)


def field(map_id="classique", humans=True, **kw):
    """Terrain vide : ni armée de départ, ni héros, ni horde."""
    w = sim.World(sim.Settings(monsters=0, map=map_id, factions=("steppes",) + ("royaume",) * (sim.OWNERS - 1), **kw))
    if humans:
        w.humans = {o: "joueur" for o in range(sim.OWNERS)}
    w.alive[:] = False
    for r in np.flatnonzero(w.reg_state != sim.REG_EMPTY):
        w._free_regiment(int(r))
    w.vacant = [[] for _ in range(sim.OWNERS)]
    w.hero_respawn[:] = 1e9
    return w


def regiment(w, kind, x, y, face=0.0, owner=0):
    r = w._new_regiment(owner, kind, x, y, face, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[kind])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = KIND_SIZE[kind]
    return r


def monster(w, x, y, kind=sim.ORC, tough=True):
    m = w._spawn(1, kind, x, y)
    if tough:
        w.hp[m] = 1e9
    return m


def run(w, secs, each=None):
    for _ in range(round(secs / DT)):
        w.step(DT)
        if each:
            each()


def gap(w, r):
    """Distance du soldat du régiment le plus exposé au monstre au sol le plus proche."""
    s = np.flatnonzero(w.alive & (w.reg == r) & (w.team == 0))
    m = np.flatnonzero(w.alive & (w.team == 1))
    return np.hypot(w.x[s][:, None] - w.x[m][None, :], w.y[s][:, None] - w.y[m][None, :]).min()


# ------------------------------------------------------------------ élan
def test_momentum_fills_in_six_seconds_of_march_and_empties_in_eight_of_rest():
    w = field()
    r = regiment(w, sim.HORSEARCHER, 2000, 300)
    run(w, 1)
    assert w.reg_gauge[r] == 0 and w.f_taken[r] == pytest.approx(1.25)           # à l'arrêt
    w.order_line(0, [r], 4000, 300, 4000, 300)
    run(w, 3.1)
    assert 48 <= w.reg_gauge[r] <= 53 and w.reg_cran[r] == 1
    assert w.f_taken[r] == pytest.approx(0.7) and w.f_atk[r] == 1.0
    run(w, 3.1)
    assert w.reg_gauge[r] == 100 and w.f_atk[r] == pytest.approx(1.35) and w.f_taken[r] == pytest.approx(0.7)
    w.order_stop(0, [r])
    run(w, 4)
    assert 40 < w.reg_gauge[r] < 60 and w.f_atk[r] == 1.0
    run(w, 4.2)
    assert w.reg_gauge[r] == 0


def test_a_blocked_order_gives_no_momentum():
    w = field()
    r = regiment(w, sim.HORSEARCHER, 2000, 300)
    w.reg_speed[r] = 0.0
    w.order_line(0, [r], 4000, 300, 4000, 300)
    run(w, 2)
    assert w.reg_moving[r] and w.reg_gauge[r] == 0


def test_the_whole_faction_shares_momentum_and_march_fire():
    for k in sim.FACTIONS["steppes"]["roster"]:
        assert UNITS[k].gauge == "momentum"
        if UNITS[k].role == "ranged":
            assert UNITS[k].march_fire == 1.0 and UNITS[k].kite, UNITS[k].id
    assert set(np.flatnonzero(KITE)) == set(SHOOTERS)


# ------------------------------------------------------------------ tir parthe, flancs
@pytest.mark.parametrize("kind", SHOOTERS)
def test_every_shooter_falls_back_when_the_horde_comes_close(kind):
    w = field()
    r = regiment(w, kind, 2500, 1500)
    monster(w, 2550, 1500)
    run(w, 1.5)
    assert w.reg_cx[r] < 2490                                            # il a reculé...
    assert w.reg_face[r] == pytest.approx(0.0)                           # ... sans se retourner
    assert not w.reg_moving[r] and w.reg_kite_t[r] < 1.0
    assert w.reg_gauge[r] > 10                                           # et l'élan monte


def test_fall_back_stops_at_kite_max_from_the_ordered_spot():
    w = field()
    r = regiment(w, sim.HORSEARCHER, 2500, 1500)
    m = monster(w, 2560, 1500)
    for _ in range(300):
        w.x[m], w.y[m] = w.reg_cx[r] + 60, w.reg_cy[r]
        w.step(DT)
    d = math.hypot(w.reg_cx[r] - 2500, w.reg_cy[r] - 1500)
    assert st.KITE_MAX - 10 < d <= st.KITE_MAX + 1e-6


def test_melee_riders_and_held_shooters_do_not_fall_back():
    w = field()
    k, h = regiment(w, sim.KHESHIG, 2500, 1000), regiment(w, sim.HORSEARCHER, 2500, 2000)
    w.order_stop(0, [h], hold=True)
    monster(w, 2560, 1000)
    monster(w, 2560, 2000)
    run(w, 1)
    assert w.reg_cx[k] == 2500 and w.reg_cx[h] == 2500


def test_riders_hit_harder_a_monster_taken_from_the_side():
    w = field()
    a = int(np.flatnonzero(w.reg == regiment(w, sim.KHESHIG, 2500, 1000))[0])
    m = monster(w, 500, 500)
    w.face[m] = 0.0
    for x, y, mult in ((520, 500, 1.0), (500, 520, 1.5), (480, 500, 1.5)):        # devant, flanc, dos
        w.x[a], w.y[a] = x, y
        assert w.rules["steppes"].flank_bonus(np.array([a]), np.array([m]))[0] == pytest.approx(mult)


# ------------------------------------------------------------------ Harceler
def turns(w, r, x, y, secs, each=None):
    """Angle total parcouru (en tours, valeur absolue cumulée dans le sens dominant) autour de (x, y)."""
    last, total = [None], [0.0]

    def track():
        a = math.atan2(w.reg_cy[r] - y, w.reg_cx[r] - x)
        if last[0] is not None:
            total[0] += (a - last[0] + math.pi) % (2 * math.pi) - math.pi
        last[0] = a
        if each:
            each()
    run(w, secs, track)
    return abs(total[0]) / (2 * math.pi)


@pytest.mark.parametrize("kind", SHOOTERS)
def test_harass_really_circles_and_keeps_full_momentum(kind):
    w = field()
    r = regiment(w, kind, 2000, 1500)
    assert w.order_harass(0, [r], 2400, 1500) == [r]
    run(w, 6)
    far = []
    assert turns(w, r, 2400, 1500, 30,
                 lambda: far.append(math.hypot(w.reg_cx[r] - 2400, w.reg_cy[r] - 1500))) > 1.0
    radius = max(st.RING_MIN, st.RING_REACH * w.ks[kind, sim.REACH])
    assert 0.7 * radius < min(far) and max(far) < 1.25 * radius
    assert not w.reg_moving[r] and w.reg_gauge[r] == 100


def test_harass_shoots_the_zone_at_full_power_without_being_caught():
    """24 orcs aux vraies vitesses du jeu : ils poursuivent le régiment 40 s sans l'accrocher, et en meurent."""
    w = field(monster_speed=0.6, troop_speed=0.8, monster_hp=3.5, monster_dps=2.75)
    r = regiment(w, sim.HORSEARCHER, 2000, 1500)
    rng = np.random.default_rng(1)
    ids = [monster(w, 2500 + rng.uniform(-70, 70), 1500 + rng.uniform(-70, 70), tough=False) for _ in range(24)]
    hp = w.hp[ids].sum()
    w.order_harass(0, [r], 2500, 1500)
    run(w, 40)
    left = w.hp[ids][w.alive[ids]].sum()
    assert left < 0.6 * hp
    assert w.reg_alive[r] >= 19                                                    # un traînard au plus


def test_harass_keeps_away_from_a_crowd_that_fills_the_zone():
    w = field(monster_speed=0.6, troop_speed=0.8)
    r = regiment(w, sim.HORSEARCHER, 2000, 1500)
    for i in range(400):
        monster(w, 2500 + 11 * (i % 20 - 10), 1500 + 11 * (i // 20 - 10))
    w.order_harass(0, [r], 2500, 1500)
    gaps = []
    run(w, 40, lambda: gaps.append(gap(w, r)))
    gaps = np.array(gaps[100:])
    assert (gaps < 26).mean() < 0.02                                    # 26 px : portée d'un orc
    assert w.reg_alive[r] == 20 and w.reg_gauge[r] == 100


@pytest.mark.parametrize("map_id", ["classique", "carrefour", "grand-carrefour", "circular", "grand-classic"])
def test_harass_anywhere_on_every_map_never_leaves_the_field_nor_gets_stuck(map_id):
    """Au hasard sur toute la carte (falaises, forêts, bords, QG) : ordre refusé, ou le régiment bouge sans cesse."""
    w = field(map_id)
    rng = np.random.default_rng(3)
    r = regiment(w, sim.HORSEARCHER, w.bx + 500, w.by - 60)
    taken = 0
    for _ in range(9):
        x, y = rng.uniform(0, w.w), rng.uniform(0, w.h)
        # posé tout près : on teste la ronde, pas le voyage
        near = [(x + d * math.cos(a), y + d * math.sin(a)) for d in (200, 300, 400) for a in np.arange(0, 6.3, 0.5)]
        near = [p for p in near if w.rules["steppes"]._open(*p, 60)]
        if not near:
            continue
        w.reg_cx[r], w.reg_cy[r] = near[0]
        men = np.flatnonzero(w.alive & (w.reg == r))
        w.x[men], w.y[men] = near[0]
        if not w.order_harass(0, [r], x, y):
            assert "pas la place" in w.private_out[-1][1]["text"]
            continue
        taken += 1
        run(w, 4)
        spots, lost = [], []

        def track(spots=spots, lost=lost, men=men):
            cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
            assert 0 < cx < w.w and 0 < cy < w.h and not w.blocked[int(cx // sim.CELL), int(cy // sim.CELL)]
            spots.append((cx, cy))
            lost.append(np.hypot(w.x[men] - cx, w.y[men] - cy).max())
        run(w, 10, track)
        s = np.array(spots)
        walked = np.hypot(*np.diff(s, axis=0).T).sum()
        assert walked > 0.5 * 10 * w.reg_speed[r] * sim.MARCH_SPEED, (map_id, x, y)
        assert np.hypot(*(s[::20] - s[0]).T).max() > 90, (map_id, x, y)             # pas un tremblement sur place
        assert np.median(lost) < 260, (map_id, x, y)                                # ses cavaliers suivent
    assert taken >= 4


def test_harass_ends_with_any_other_order():
    w = field()
    r = regiment(w, sim.HUNTER, 2000, 1500)
    orders = w.rules["steppes"].orders
    for other in (lambda: w.order_line(0, [r], 1000, 1500, 1000, 1500), lambda: w.order_stop(0, [r]),
                  lambda: w.order_line(0, [r], 1000, 1500, 1000, 1500, queue=True),
                  lambda: (w._free_regiment(r), w.step(DT))):
        assert w.order_harass(0, [r], 2400, 1500) == [r] and r in orders
        assert w.game_state()["harass"] == {r: [2400, 1500, 144]}
        w.step(DT)
        other()
        assert r not in orders


def test_harass_is_for_mounted_shooters_of_that_commander():
    w = field()
    k, s = regiment(w, sim.KHESHIG, 2000, 1000), regiment(w, sim.HUNTER, 2000, 1500)
    other = regiment(w, sim.HUNTER, 2000, 2000, owner=1)
    assert w.order_harass(0, [k, other], 2400, 1500) == []
    assert "réservé" in w.private_out[-1][1]["text"]
    assert w.order_harass(0, [k, s, other, 999], 2400, 1500) == [s]
    assert w.static_info()["harass"]["kinds"] == sorted(SHOOTERS)
    msg = client_msg.validate_python({"t": "harass", "regs": [s], "x": 2400, "y": 1500})
    assert msg.t == "harass" and (msg.x, msg.y) == (2400, 1500)


def test_two_regiments_share_the_ring():
    w = field()
    a, b = regiment(w, sim.HORSEARCHER, 2000, 1400), regiment(w, sim.HORSEARCHER, 2000, 1600)
    assert w.order_harass(0, [a, b], 2500, 1500) == [a, b]
    run(w, 10)
    d = []
    run(w, 15, lambda: d.append(math.hypot(w.reg_cx[a] - w.reg_cx[b], w.reg_cy[a] - w.reg_cy[b])))
    assert np.median(d) > 150


# ------------------------------------------------------------------ compétences
def test_barbed_arrows_slow_what_they_hit_only_while_active():
    w = field()
    r = regiment(w, sim.HUNTER, 2000, 1500)
    m = monster(w, 2150, 1500)
    w.step(DT)
    assert w.slow[m] == 1.0
    assert w.use_ability(0, [r], 0) == 1
    run(w, 0.2)
    assert w.slow[m] == pytest.approx(0.5) and w.game_state()["barbed"] == [m]
    run(w, 8)
    assert w.slow[m] == 1.0 and "barbed" not in w.game_state()


def test_gale_throws_the_pursuers_back():
    w = field()
    r = regiment(w, sim.WINDSHAMAN, 2000, 1500)
    assert w.use_ability(0, [r], 0) == 0                                  # personne : rien n'est dépensé
    assert w.reg_cd[r, 0] == 0
    m, boss = monster(w, 2130, 1500), monster(w, 2130, 1560, kind=sim.WARLORD)
    w.ks[[sim.ORC, sim.WARLORD], sim.SPEED] = 0.0
    w.reg_hold[r] = True
    assert w.use_ability(0, [r], 0) == 1
    run(w, 1.2)
    assert w.x[m] - 2130 == pytest.approx(120, abs=12) and abs(w.x[boss] - 2130) < 15


def test_lasso_holds_the_biggest_monster_in_reach():
    w = field()
    r = regiment(w, sim.LASSO, 2000, 1500)
    w.reg_hold[r] = True
    assert w.use_ability(0, [r], 0) == 0
    monster(w, 2060, 1500, kind=sim.RAT)
    troll, far = monster(w, 2070, 1520, kind=sim.TROLL), monster(w, 2300, 1500, kind=sim.WARLORD)
    assert w.use_ability(0, [r], 0) == 1
    fx = w.fx_out[-1]
    assert fx["unit"] == troll and not fx["boss"]
    assert w.ice_t[troll] == pytest.approx(4.0) and w.slow[far] == 1.0
    run(w, 4.2)
    assert w.slow[troll] == 1.0
    w.x[far], w.y[far] = 2070, 1490
    w.reg_cd[r] = 0
    assert w.use_ability(0, [r], 0) == 1 and w.fx_out[-1]["boss"]
    assert w.slow[far] == pytest.approx(0.5) and w.ice_t[far] == 0           # un boss : ralenti seulement


@pytest.mark.parametrize("gauge, power", [(0, 1.0), (50, 2.0), (100, 3.0)])
def test_khan_charge_spends_momentum_for_a_harder_charge(gauge, power):
    def hurt(cast):
        w = field()
        r = regiment(w, sim.KHESHIG, 2000, 1500)
        w.step(DT)
        w.reg_gauge[r] = gauge
        ids = [monster(w, 2020, 1500 + 12 * i) for i in range(-6, 7)]
        w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
        w.step(DT)
        w.reg_gauge[r] = gauge
        w.reg_charge[r] = 0.0
        if cast:
            assert w.use_ability(0, [r], 0) == 1 and w.reg_gauge[r] == 0
        else:
            w.reg_charge[r], w.reg_gauge[r] = sim.CHARGE_TIME, 0.0
        hp = w.hp[ids].sum()
        run(w, 1.9)
        return hp - w.hp[ids].sum()
    assert hurt(True) == pytest.approx(power * hurt(False), rel=0.12)


def test_khan_charge_needs_the_horde_nearby():
    w = field()
    r = regiment(w, sim.KHESHIG, 2000, 1500)
    w.reg_gauge[r] = 80
    monster(w, 2600, 1500)
    assert w.use_ability(0, [r], 0) == 0 and w.reg_gauge[r] == 80 and w.reg_cd[r, 0] == 0


@pytest.mark.parametrize("map_id, x, y", [("classique", 2500, 1500), ("grand-carrefour", None, None)])
def test_feint_draws_the_horde_away(map_id, x, y):
    """Carte sans chemins, puis avec : les monstres proches suivent l'appât, puis reprennent leur vie."""
    w = field(map_id)
    if x is None:                                                             # sur un chemin de la horde
        x, y = np.array(w.map.paths[0][0][:2]).mean(axis=0)
    x, y = float(x), float(y)
    side = next(s for s in ((0, 1), (0, -1), (1, 0), (-1, 0))
                if w.clear_run(x, y, math.atan2(s[1], s[0]), 700, 16) >= 700)
    r = regiment(w, sim.LIGHTLANCER, x + 150 * side[0], y + 150 * side[1])
    ids = np.array([monster(w, x + 14 * i, y + 14 * j) for i in range(-3, 4) for j in range(-1, 2)])
    away = monster(w, x - 400 * side[0], y - 400 * side[1])
    w.ks[sim.ORC, sim.SPEED] = 60.0
    assert w.use_ability(0, [r], 0) == 1
    w.order_line(0, [r], x + 600 * side[0], y + 600 * side[1], x + 600 * side[0], y + 600 * side[1])
    w.step(DT)
    assert set(w.game_state()["baited"]) == set(ids.tolist())
    assert away not in w.game_state()["baited"]
    run(w, 7)
    moved = (w.x[ids] - x) * side[0] + (w.y[ids] - y) * side[1]
    assert np.median(moved) > 250
    run(w, 3.5)
    assert "baited" not in w.game_state() and not w.rules["steppes"].baits


def test_baited_monster_leaves_its_opponent_unless_it_is_blocked():
    w = field()
    bait, wall = regiment(w, sim.LIGHTLANCER, 2000, 1300), regiment(w, sim.SWORD, 2000, 1500, owner=1)
    m = monster(w, 2022, 1560)
    seen = []
    run(w, 0.8, lambda: seen.append(w.anim[m] == sim.ANIM_ATTACK))
    assert any(seen)
    assert w.use_ability(0, [bait], 0) == 0                                   # trop loin (260 px)
    w.reg_cy[bait] = w.reg_ty[bait] = 1340
    assert w.use_ability(0, [bait], 0) == 1
    seen.clear()
    run(w, 0.4, lambda: seen.append(w.anim[m] == sim.ANIM_ATTACK))
    assert not any(seen)                                                      # il lâche les épéistes...
    trapped = field()
    bait, wall = regiment(trapped, sim.LIGHTLANCER, 1900, 1500), regiment(trapped, sim.SWORD, 2000, 1500, owner=1)
    m = monster(trapped, 2022, 1500)
    trapped.reg_files[wall] = 40
    run(trapped, 1.5)
    assert trapped.use_ability(0, [bait], 0) == 1
    run(trapped, 4)
    assert trapped.reg_alive[wall] < 40 or trapped.anim[m] == sim.ANIM_ATTACK      # ... mais bloqué, il se rebat


def test_bait_is_forgotten_with_the_regiment_and_with_the_monster():
    w = field()
    r = regiment(w, sim.LIGHTLANCER, 2000, 1500)
    ids = [monster(w, 2150, 1500 + 20 * i) for i in range(5)]
    w.use_ability(0, [r], 0)
    w.hp[ids[0]] = 0
    w.step(DT)
    assert w.rules["steppes"].bait_t[ids[0]] == 0
    w._free_regiment(r)
    w.step(DT)
    assert not w.rules["steppes"].baits and not (w.rules["steppes"].bait_t > 0).any()


# ------------------------------------------------------------------ IA
def test_ai_shooters_go_harass_then_come_back():
    w = field(humans=False)
    w.phase, w.wave = sim.PHASE_WAVE, 1
    r = regiment(w, sim.HORSEARCHER, 1400, 800)
    ids = [monster(w, 1750 + 12 * (i % 5), 800 + 12 * (i // 5)) for i in range(15)]
    run(w, 1)
    assert r in w.rules["steppes"].orders
    w.alive[ids] = False
    run(w, 25)
    assert r not in w.rules["steppes"].orders
    assert math.hypot(w.reg_cx[r] - 1400, w.reg_cy[r] - 800) < 5


def test_ai_lancers_lead_the_horde_behind_an_allied_line():
    w = field(humans=False)
    w.phase, w.wave = sim.PHASE_WAVE, 1
    r = regiment(w, sim.LIGHTLANCER, 1700, 800)
    for i in range(15):
        monster(w, 1880 + 12 * (i % 5), 780 + 12 * (i // 5))
    run(w, 1)
    assert w.reg_cd[r, 0] == 0                                                 # personne derrière : il garde l'appât
    line = regiment(w, sim.SWORD, 1350, 800, owner=1)
    run(w, 1)
    assert w.reg_cd[r, 0] > 0 and w.reg_moving[r]
    assert w.reg_tx[r] < w.reg_cx[line]


def test_other_factions_pay_nothing():
    w = sim.World(sim.Settings(monsters=50))
    w.step(DT)
    w.step(DT)
    assert not w.rules["steppes"].here and "harass" not in w.game_state()
