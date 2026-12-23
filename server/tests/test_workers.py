"""Ouvriers (22/12/2026, content/workers.py) : récolte, chantiers bâtis à la main, pause, entraide, formation au QG,
file de recrutement PAR caserne et cadence de sortie."""
import math

import numpy as np
import pytest

from app.content import workers as wk
from app.content.buildings import BARRACKS, BUILDINGS, MAX_BUILDINGS, PALISADE, TOWER
from app.content.units import KIND_SIZE, REG_COST, UNITS, WORKER_KINDS
from app.models import client_msg
from app.sim import (
    BASE_R,
    CELL,
    FACTIONS,
    HALL_OF,
    MAX_REGS_PER_OWNER,
    ORC,
    OWNERS,
    PHASE_PAUSE,
    QUEUE_MAX,
    REG_EMPTY,
    REG_REFORM,
    REG_TIME,
    TICK_RATE,
    Settings,
    World,
)

DT = 1 / TICK_RATE


def world(workers=2, prebuilt=False, humans=(0, 1, 2, 3), **kw) -> World:
    w = World(Settings(monsters=0, waves=0, workers=workers, prebuilt=prebuilt, **kw))
    w.humans = {o: f"j{o}" for o in humans}
    return w


def run(w: World, seconds: float) -> None:
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def until(w: World, cond, limit: float = 120.0) -> float:
    t = 0.0
    while not cond():
        w.step(DT)
        t += DT
        assert t < limit, "condition jamais remplie"
    return t


def spot(w: World, owner: int, btype: int = BARRACKS, hall: int = 0) -> tuple[float, float]:
    """Un emplacement permis près du QG."""
    for r in (300, 380, 460, 560, 660):
        for a in np.linspace(-1.2, 1.2, 13):
            x, y = w.bx + r * math.cos(a), w.by + r * math.sin(a)
            if w.can_build(owner, btype, x, y, hall) is None:
                return x, y
    raise AssertionError("aucun emplacement")


def site(w: World, owner: int, crew, btype: int = BARRACKS, hall: int = 0) -> int:
    """Pose un chantier, renvoie sa place."""
    before = set(np.flatnonzero(w.b_type >= 0).tolist())
    x, y = spot(w, owner, btype, hall)
    assert w.construct(owner, btype, x, y, hall if BUILDINGS[btype].hall else -1, crew)
    return (set(np.flatnonzero(w.b_type >= 0).tolist()) - before).pop()


# ---------------------------------------------------------------- l'unité
def test_every_faction_has_its_own_worker():
    kinds = [FACTIONS[f]["worker"] for f in FACTIONS]
    assert sorted(kinds) == list(WORKER_KINDS) and len(set(kinds)) == len(FACTIONS) == 8
    assert all(UNITS[k].role == "worker" for k in kinds)


def test_a_real_game_starts_with_workers_and_no_barracks():
    w = World(Settings(monsters=0, workers=5, prebuilt=False, map="grand-carrefour"))
    assert not (w.b_type >= 0).any()
    for o in range(OWNERS):
        mine = w.workers_of(o)
        assert len(mine) == 5 and (w.w_task[mine] == wk.TO_ORE).all()
        assert not w.recruit(o, FACTIONS[w.faction[o]]["roster"][0])       # rien à recruter sans caserne


def test_workers_are_not_soldiers():
    """Ni régiment, ni dans les effectifs, ni un mur pour la horde ; leur commandant est lisible dans le flux."""
    w = world(workers=3)
    n = w.counts()[0]
    assert (w.reg[w.workers_of(1)] == -1).all()
    assert int((w.alive & (w.team == 0)).sum()) == n
    assert ((w._flags(w.workers_of(2)) >> 5) & 3 == 2).all()


# ---------------------------------------------------------------- récolte
def test_gold_is_credited_only_when_it_reaches_the_hq():
    w = world(workers=1)
    u = int(w.workers_of(0)[0])
    w.gold[:] = 0
    until(w, lambda: w.w_task[u] == wk.CARRY)
    assert w.gold[0] == 0 and w.w_cargo[u] > 0
    load = w.w_cargo[u]
    until(w, lambda: w.w_cargo[u] == 0)
    assert w.gold[0] == pytest.approx(load)
    assert math.hypot(w.x[u] - w.bx, w.y[u] - w.by) <= BASE_R + 1
    assert w.w_task[u] == wk.TO_ORE                                       # et il y retourne tout seul


def test_a_deposit_is_shared_by_all_commanders():
    w = world(workers=2)
    for o in range(OWNERS):
        assert w.order_workers(o, w.workers_of(o).tolist(), "mine", 0) == 2
    w.gold[:] = 0
    run(w, 60)
    assert (w.gold > 0).all()


def test_a_team_draws_the_income_written_on_the_map():
    w = world(workers=wk.ORE_TEAM)
    w.order_workers(0, w.workers_of(0).tolist(), "mine", 0)
    run(w, 40)
    g0 = w.gold[0]
    run(w, 120)
    assert (w.gold[0] - g0) / 120 == pytest.approx(w.dep[0, 2], rel=0.15)


def test_farther_and_richer_deposits_give_bigger_loads():
    w = world(map="grand-carrefour")
    order = np.argsort(w.dep_dist)
    assert w.dep_load[order[-1]] > 10 * w.dep_load[order[0]]


def test_mining_slots_are_limited():
    w = world(workers=wk.WORKERS_MAX)
    w.order_workers(0, w.workers_of(0).tolist(), "mine", 0)
    until(w, lambda: (w.w_task[w.workers_of(0)] == wk.WAIT_ORE).any())
    for _ in range(200):
        w.step(DT)
        assert ((w.w_task == wk.MINING) & (w.w_dep == 0) & w.alive).sum() <= wk.MINE_SLOTS


@pytest.mark.parametrize("name", ["grand-carrefour", "carrefour", "circular", "grand-classic", "classique"])
def test_every_deposit_of_every_map_can_be_worked(name):
    w = World(Settings(monsters=0, waves=0, map=name))
    assert (w.dep_load > 0).all()
    near = np.flatnonzero(w.dep_dist <= wk.HOME_DEPOSIT_R)
    assert len(near) * wk.MINE_SLOTS >= 16                                  # de la place à l'abri pour les départs
    for x, y in w.dep[:, :2]:
        assert w._find_path(w.bx, w.by, x, y) is not None


# ---------------------------------------------------------------- chantiers
def test_only_a_worker_can_build():
    w = world()
    x, y = spot(w, 0)
    assert not w.construct(0, BARRACKS, x, y, 0, [])
    assert not w.construct(0, BARRACKS, x, y, 0, w.workers_of(1).tolist())  # ceux d'un autre commandant
    soldier = int(np.flatnonzero(w.alive & (w.team == 0) & (w.reg == 0))[0])
    assert not w.construct(0, BARRACKS, x, y, 0, [soldier])
    assert not (w.b_type >= 0).any()


def test_a_site_only_rises_while_a_worker_is_on_it():
    w = world()
    w.gold[0] = 1000
    u = int(w.workers_of(0)[0])
    b = site(w, 0, [u])
    assert w.w_task[u] == wk.TO_SITE
    w.step(DT)
    assert w.b_prog[b] == 0 and w.b_stall[b] == 2                           # il est encore en chemin
    until(w, lambda: w.w_task[u] == wk.BUILDING)
    run(w, 5)
    half = w.b_prog[b]
    assert 0.2 < half < 0.3 and w.b_stall[b] == 0
    assert w.order_workers(0, [u], "stop") == 1                             # annuler = mettre en pause
    g = w.gold[0]
    run(w, 5)
    assert w.w_task[u] == wk.IDLE and w.b_stall[b] == 2
    assert w.b_prog[b] == pytest.approx(half, abs=0.01) and w.gold[0] >= g  # rien de perdu, rien de payé
    other = int(w.workers_of(0)[1])
    assert w.order_workers(0, [other], "build", b) == 1                     # un AUTRE ouvrier reprend
    until(w, lambda: w.b_prog[b] >= 1)
    assert w.b_hp[b] == pytest.approx(BUILDINGS[BARRACKS].hp)


def test_the_whole_price_is_paid_whatever_the_crew():
    for n in (1, 4):
        w = world(workers=4)
        w.gold[0] = 1000
        crew = w.workers_of(0)[:n].tolist()
        w.order_workers(0, w.workers_of(0).tolist(), "stop")                # (personne ne rapporte d'or)
        b = site(w, 0, crew)
        until(w, lambda b=b, w=w: w.b_prog[b] >= 1)
        assert w.gold[0] == pytest.approx(1000 - BUILDINGS[BARRACKS].cost, abs=0.01)


def test_several_workers_build_faster():
    assert [round(float(wk.build_rate(n)), 2) for n in (0, 1, 2, 4)] == [0, 1, 1.33, 2]
    times = []
    for n in (1, 4):
        w = world(workers=4)
        w.gold[0] = 1000
        b = site(w, 0, w.workers_of(0)[:n].tolist())
        until(w, lambda w=w, n=n: (w.w_task[w.workers_of(0)] == wk.BUILDING).sum() == n)
        p0 = w.b_prog[b]
        times.append(until(w, lambda b=b, w=w: w.b_prog[b] >= 1) / (1 - p0))
    assert times[0] == pytest.approx(BUILDINGS[BARRACKS].build_time, abs=0.3)
    assert times[0] / times[1] == pytest.approx(2.0, rel=0.05)


def test_no_gold_stops_the_site_but_keeps_the_worker_on_it():
    w = world(workers=1)
    u = int(w.workers_of(0)[0])
    b = site(w, 0, [u])
    until(w, lambda: w.w_task[u] == wk.BUILDING)
    w.gold[0] = 0
    p = w.b_prog[b]
    run(w, 2)
    assert w.b_stall[b] == 1 and w.b_prog[b] == p and w.w_task[u] == wk.BUILDING
    w.gold[0] = 1000
    run(w, 2)
    assert w.b_prog[b] > p


def test_the_builder_goes_back_to_his_deposit():
    w = world(workers=1)
    w.gold[0] = 1000
    u = int(w.workers_of(0)[0])
    d = int(w.w_dep[u])
    b = site(w, 0, [u])
    until(w, lambda: w.b_prog[b] >= 1)
    run(w, 0.2)
    assert w.w_dep[u] == d and w.w_task[u] == wk.TO_ORE


def test_queued_sites_are_built_one_after_the_other():
    w = world(workers=1)
    w.gold[0] = 2000
    u = int(w.workers_of(0)[0])
    a = site(w, 0, [u])
    x, y = spot(w, 0, TOWER)
    assert w.construct(0, TOWER, x, y, -1, [u], queue=True)
    assert w.w_job[u] == a and len(w.w_jobs[u]) == 2
    until(w, lambda: ((w.b_type >= 0) & (w.b_prog >= 1)).sum() == 2)
    assert w.b_prog[a] >= 1


def test_a_wall_is_shared_between_its_builders():
    w = world(workers=3)
    w.gold[0] = 1000
    crew = w.workers_of(0).tolist()
    n = w.construct_wall(0, PALISADE, w.bx + 720, w.by - 100, w.bx + 720, w.by + 100, crew)
    assert n >= 3
    assert len({int(w.w_job[u]) for u in crew}) == 3                        # chacun son tronçon
    until(w, lambda: (w.b_prog[w.b_type == PALISADE] >= 1).all())


def test_scrapping_a_site_gives_part_of_the_gold_back():
    w = world(workers=1)
    w.gold[0] = 1000
    u = int(w.workers_of(0)[0])
    b = site(w, 0, [u])
    until(w, lambda: w.b_prog[b] >= 0.5)
    g, spent = w.gold[0], BUILDINGS[BARRACKS].cost * w.b_prog[b]
    assert not w.scrap(1, b)                                                # pas le chantier d'un autre
    assert w.scrap(0, b)
    assert w.gold[0] == pytest.approx(g + spent * wk.SCRAP_REFUND) and w.b_type[b] == -1
    run(w, 0.2)
    assert w.w_task[u] != wk.BUILDING                                       # il est libéré
    assert not w.scrap(0, b)


def test_orders_only_reach_my_own_workers():
    w = world()
    other = w.workers_of(1).tolist()
    before = w.w_task[other].copy()
    assert w.order_workers(0, other, "stop") == 0
    assert (w.w_task[other] == before).all()
    mine = w.workers_of(0).tolist()
    for do, target in (("mine", 63), ("mine", -1), ("build", 5), ("build", MAX_BUILDINGS + 3), ("danse", 0)):
        assert w.order_workers(0, mine, do, target) == 0


def test_a_worker_told_to_move_stays_there():
    w = world(workers=1)
    u = int(w.workers_of(0)[0])
    assert w.order_workers(0, [u], "move", x=w.bx + 350, y=w.by + 60) == 1
    run(w, 12)
    assert w.w_task[u] == wk.IDLE
    assert math.hypot(w.x[u] - w.bx - 350, w.y[u] - w.by - 60) < 10



def test_a_paused_builder_remembers_his_deposit():
    """Arrêté sur un chantier puis renvoyé dessus, il retourne ensuite à sa récolte."""
    w = world(workers=1)
    w.gold[0] = 1000
    u = int(w.workers_of(0)[0])
    d = int(w.w_dep[u])
    b = site(w, 0, [u])
    until(w, lambda: w.w_task[u] == wk.BUILDING)
    w.order_workers(0, [u], "stop")
    run(w, 1)
    assert w.w_task[u] == wk.IDLE
    w.order_workers(0, [u], "build", b)
    until(w, lambda: w.b_prog[b] >= 1)
    run(w, 0.2)
    assert w.w_task[u] == wk.TO_ORE and w.w_dep[u] == d


def test_idle_workers_do_not_count_as_miners_of_the_first_deposit():
    w = world(workers=10)
    for o in range(4):
        w.order_workers(o, w.workers_of(o).tolist(), "stop")
    assert (w.w_dep[w.alive & (w.team == 2)] == -1).all()
    assert w._home_deposit(0) == 0                             # (comptés au gisement 0, ils l'auraient fait éviter)


def test_a_blocked_place_around_the_ore_is_not_a_dead_end():
    w = world(workers=8)
    x, y = w.dep[0, :2]
    rock = np.s_[int((x + 20) // CELL):int((x + 90) // CELL), int((y - 40) // CELL):int((y + 40) // CELL)]
    w.blocked[rock] = True
    w.march_cost[rock] = w.plain_cost[rock] = 0
    mine = w.workers_of(0).tolist()
    assert w.order_workers(0, mine, "mine", 0) == 8
    assert (w.w_task[mine] == wk.TO_ORE).all()
    assert not w.blocked[(w.w_gx[mine] // CELL).astype(int), (w.w_gy[mine] // CELL).astype(int)].any()


def test_move_order_at_the_edge_of_the_map_or_behind_a_wall():
    """Un groupe envoyé au bord (points hors carte) ou là où l'on ne va pas à pied : aucun ne s'arrête."""
    w = world(workers=8, map="grand-carrefour")
    crew = w.workers_of(0).tolist()
    for x, y in ((0, 0), (w.w, w.h), (8330, 10)):
        assert w.order_workers(0, crew, "move", x=x, y=y) == 8
    i, j = np.argwhere(w.perch & ~w.blocked)[0]
    assert w.order_workers(0, crew, "move", x=(i + 0.5) * CELL, y=(j + 0.5) * CELL) == 8


def test_a_freed_slot_leaves_every_job_list():
    """La place d'un chantier abandonné resservira : l'ouvrier qui l'avait en file ne doit pas bâtir l'autre."""
    w = world(workers=2)
    w.gold[:] = 5000
    a, b = w.workers_of(0).tolist()
    s0, s1 = site(w, 0, [a]), None
    x, y = spot(w, 0, TOWER)
    w.construct(0, TOWER, x, y, -1, [a], True)
    s1 = int(w.w_jobs[a][1])
    w.scrap(0, s1)
    assert w.w_jobs[a] == [s0]
    assert site(w, 0, [b]) == s1                               # même place, autre chantier
    w.order_workers(0, [b], "stop")
    until(w, lambda: w.b_prog[s0] >= 1)
    run(w, 5)
    assert w.w_task[a] in (wk.TO_ORE, wk.WAIT_ORE, wk.MINING, wk.CARRY) and w.b_prog[s1] < 1


def test_shift_orders_come_after_the_building_jobs():
    w = world(workers=2)
    w.gold[:] = 5000
    a, b = w.workers_of(0).tolist()
    s0 = site(w, 0, [a, b])
    assert w.order_workers(0, [a], "mine", 1, queue=True) == 1
    assert w.order_workers(0, [b], "move", x=w.bx + 260, y=w.by, queue=True) == 1
    assert w.w_job[a] == w.w_job[b] == s0
    until(w, lambda: w.b_prog[s0] >= 1)
    run(w, 0.2)
    assert w.w_dep[a] == 1 and w.w_task[a] == wk.TO_ORE and w.w_task[b] == wk.MOVE
    until(w, lambda: w.w_task[b] == wk.IDLE)
    assert math.hypot(w.x[b] - w.bx - 260, w.y[b] - w.by) < 30


def wall(w, crew, n=6, queue=False):
    """Une palissade de n tronçons à un endroit permis."""
    r = BUILDINGS[PALISADE].radius
    for d in (460, 560, 660, 760):
        for a in np.linspace(-1.2, 1.2, 25):
            x, y = w.bx + d * math.cos(a), w.by + d * math.sin(a)
            if all(w.can_build(0, PALISADE, x, y + r * (2 * i + 1)) is None for i in range(n)):
                return w.construct_wall(0, PALISADE, x, y, x, y + 2 * r * n, crew, queue)
    raise AssertionError("aucun emplacement")


def test_a_paused_palisade_is_resumed_as_a_whole():
    w = world(workers=2)
    w.gold[:] = 5000
    crew = w.workers_of(0).tolist()
    assert wall(w, crew) == 6
    w.order_workers(0, crew, "stop")
    segs = np.flatnonzero(w.b_type == PALISADE)
    assert w.order_workers(0, crew, "build", int(segs[3])) == 2
    until(w, lambda: (w.b_prog[segs] >= 1).all())


def test_long_palisades_are_all_in_the_job_list():
    w = world(workers=1)
    u = int(w.workers_of(0)[0])
    placed = sum(wall(w, [u], 8, True) for _ in range(9))
    assert placed == 72 == len(w.w_jobs[u])


def test_a_refused_palisade_does_not_stop_the_builders():
    w = world(workers=1)
    w.gold[:] = 5000
    crew = w.workers_of(0).tolist()
    s0 = site(w, 0, crew)
    assert w.construct_wall(0, PALISADE, w.bx, w.by, w.bx + 40, w.by, crew) == 0
    assert w.w_job[crew[0]] == s0


def test_deposit_on_the_very_edge_does_not_crash():
    w = world()
    w.dep = np.vstack([w.dep, [w.w, w.h, 2.0]])
    walk, load = w._ore_loads()
    assert len(walk) == len(load) == len(w.dep)


# ---------------------------------------------------------------- IA et bâtiments
@pytest.mark.parametrize("map_id", ["grand-carrefour", "carrefour", "circular", "grand-classic"])
def test_ai_finds_room_for_all_its_barracks(map_id):
    w = world(workers=0, humans=(), map=map_id)
    for o in range(OWNERS):
        for h in FACTIONS[w.faction[o]]["halls"] * 2:          # (une seconde de chaque quand elle est riche)
            assert w._ai_place(o, BARRACKS, h), (map_id, o, h)


def test_ai_drops_the_useless_sites_of_a_player_who_left():
    w = world(workers=2)
    crew = w.workers_of(0).tolist()
    w.gold[:] = 5000
    for _ in range(3):
        site(w, 0, crew, hall=0)
    wall(w, crew)
    site(w, 0, crew, btype=TOWER)
    w.release_commander(0)
    left = np.flatnonzero((w.b_type >= 0) & (w.b_owner == 0))
    assert sorted(w.b_type[left].tolist()) == sorted([BARRACKS, TOWER])


def test_ai_without_deposits_still_trains_builders():
    w = world(workers=0, humans=())
    w.dep = np.zeros((0, 3))
    w.dep_load = w.dep_dist = np.zeros(0)
    w.gold[:] = 500
    w._ai_workers(0)
    assert w.train_n[0] == 1


# ---------------------------------------------------------------- danger
def test_a_worker_killed_on_the_way_loses_his_gold():
    w = world(workers=1)
    u = int(w.workers_of(0)[0])
    w.gold[:] = 0
    until(w, lambda: w.w_task[u] == wk.CARRY)
    w.hp[u] = 1.0
    w._spawn(1, ORC, w.x[u] + 6, w.y[u])
    until(w, lambda: len(w.workers_of(0)) == 0, 2)
    run(w, 1)
    assert w.gold[0] == 0 and w.w_owner[u] == -1


def test_the_horde_goes_after_an_exposed_worker():
    w = world(workers=1, map="grand-carrefour")
    u = int(w.workers_of(0)[0])
    w.order_workers(0, [u], "stop")
    d = int(np.argmax(w.dep_dist))
    w.x[u], w.y[u] = w.dep[d, 0], w.dep[d, 1]
    m = w._spawn(1, ORC, w.x[u] + 200, w.y[u])
    until(w, lambda: not w.alive[u] or w.team[u] != 2, 20)
    assert w.alive[m]


# ---------------------------------------------------------------- formation des ouvriers
def test_training_a_worker():
    w = world(workers=1)
    w.gold[0] = wk.WORKER_COST
    assert w.train(0) and w.gold[0] == 0
    assert not w.train(0)                                                   # plus d'or
    run(w, wk.WORKER_TIME + 0.2)
    assert len(w.workers_of(0)) == 2 and w.w_dep[w.workers_of(0)].min() >= 0
    w.gold[0] = 10_000
    assert sum(w.train(0) for _ in range(20)) == wk.TRAIN_QUEUE
    g = w.gold[0]
    assert w.train(0, -1) and w.gold[0] == g + wk.WORKER_COST


def test_workers_are_capped():
    w = world(workers=wk.WORKERS_MAX - 1)
    w.gold[0] = 1000
    assert w.train(0) and not w.train(0)


# ---------------------------------------------------------------- casernes : une file chacune
def disband(w: World) -> None:
    """Plus aucun régiment (les héros restent) : de la place, et des pas plus rapides."""
    w.alive[(w.team == 0) & ~w.reg_hero[w.reg]] = False
    w.reg_state[~w.reg_hero] = REG_EMPTY


def barracks(w: World, owner: int, kind: int, n: int) -> list[int]:
    """n casernes terminées, au niveau qui forme ce type."""
    out = []
    hall, tier = HALL_OF[kind]
    for _ in range(n):
        x, y = spot(w, owner, BARRACKS, hall)
        out.append(w._add_building(BARRACKS, owner, x, y, hall, done=True))
        w.b_tier[out[-1]] = tier
    return out


@pytest.mark.parametrize("faction", list(FACTIONS))
def test_every_regiment_comes_out_in_thirty_seconds(faction):
    """Quel que soit l'effectif : 40 épéistes, 15 cavaliers ou 4 chars."""
    w = world(workers=0, factions=(faction,) * 4)
    disband(w)
    w.gold[0] = 5000
    roster = FACTIONS[faction]["roster"]
    for kind in roster:
        barracks(w, 0, kind, 1)
        assert w.recruit(0, kind)
    w.step(DT)
    regs = w.b_reg[w.b_reg >= 0]
    assert len(regs) == len(roster)
    run(w, REG_TIME - 1)
    assert (w.reg_state[regs] == REG_REFORM).all()                          # pas un de complet avant l'heure
    run(w, 1.2)
    assert (w.reg_state[regs] != REG_REFORM).all()
    assert (w.reg_alive[regs] == KIND_SIZE[w.reg_kind[regs]]).all()


def test_one_barracks_one_regiment_at_a_time_two_barracks_two():
    for n, together in ((1, 1), (2, 2)):
        w = world(workers=0)
        w.gold[0] = 5000
        barracks(w, 0, 0, n)
        assert w.recruit(0, 0) and w.recruit(0, 0)
        w.step(DT)
        assert (w.b_reg >= 0).sum() == together
        run(w, REG_TIME + 0.5)
        assert w._used_regs(0) == 6 + 2 and w.queued(0) == 0
        assert (w.b_reg >= 0).sum() == 2 - together                         # une seule caserne : le 2e commence ici


def test_each_barracks_has_its_own_queue():
    w = world(workers=0)
    w.gold[0] = 5000
    disband(w)                                                              # (la place ne manque pas)
    a, b = barracks(w, 0, 0, 2)
    assert all(w.recruit(0, 0, a) for _ in range(QUEUE_MAX)) and not w.recruit(0, 0, a)
    assert w.recruit(0, 0)                                                  # sans préciser : la moins chargée
    assert len(w.b_queue[b]) == 1
    g = w.gold[0]
    assert w.cancel_recruit(0, a, 0) and w.gold[0] == g + REG_COST[0]
    assert not w.cancel_recruit(1, a, 0) and not w.cancel_recruit(0, b, 3)


def test_the_regiment_cap_counts_every_queue():
    w = world(workers=0)
    w.gold[0] = 9000
    barracks(w, 0, 0, 3)
    assert sum(w.recruit(0, 0) for _ in range(12)) == MAX_REGS_PER_OWNER - 6


def test_a_destroyed_barracks_gives_the_unborn_back():
    w = world(workers=0)
    w.gold[0] = 1000
    (b,) = barracks(w, 0, 0, 1)
    w.recruit(0, 0)
    w.recruit(0, 0)
    run(w, REG_TIME / 2)
    r = int(w.b_reg[b])
    out = int(w.reg_alive[r])
    w.b_hp[b] = 1.0
    m = w._spawn(1, ORC, w.b_x[b] + 40, w.b_y[b])
    w._hit_buildings(np.array([b]), np.array([m]), 10.0)
    assert w.b_type[b] == -1
    unit = REG_COST[0] / KIND_SIZE[0]
    assert w.gold[0] == pytest.approx(1000 - out * unit)
    w.alive[m] = False
    run(w, 0.2)
    assert w.reg_state[r] != REG_REFORM and w.reg_alive[r] == out           # ceux qui sont dehors combattent


# ---------------------------------------------------------------- IA et messages
def test_the_ai_builds_and_grows_with_its_workers():
    w = world(workers=5, humans=(), map="grand-carrefour")
    run(w, 60)
    for o in range(OWNERS):
        assert (w.b_type[w.b_owner == o] == BARRACKS).any()
        assert len(w.workers_of(o)) >= 5
        assert w.ore_gold[o] > 60


def test_the_ai_replaces_a_lost_regiment_starting_from_nothing():
    w = world(workers=5, humans=(), map="grand-carrefour")
    want = w._used_regs(0) + len(w.vacant[0])
    until(w, lambda: w._used_regs(0) >= want, 300)


def test_messages_are_validated():
    ok = [{"t": "work", "do": "mine", "u": [3], "id": 0}, {"t": "train"}, {"t": "train", "n": -1},
          {"t": "scrap", "b": 4},
          {"t": "construct", "u": [1, 2], "b": 0, "x": 10, "y": 10, "kind": 0, "queue": True},
          {"t": "recruit", "kind": 3, "b": 7}, {"t": "cancel_recruit", "b": 7, "i": 0}]
    for m in ok:
        client_msg.validate_python(m)
    for m in ({"t": "work", "do": "mine", "u": []}, {"t": "work", "do": "voler", "u": [1]}, {"t": "train", "n": 50},
              {"t": "construct", "b": 0, "x": 10, "y": 10}):
        with pytest.raises(ValueError):
            client_msg.validate_python(m)


def test_player_state_describes_workers_and_barracks():
    w = world(workers=1)
    w.gold[0] = 1000
    (b,) = barracks(w, 0, 0, 1)
    w.recruit(0, 0)
    w.recruit(0, 0)
    w.step(DT)
    me = w.player_state(0)
    assert me["barracks"] == [[b, 0, [0], int(KIND_SIZE[0]), 0, 0]]
    u = int(w.workers_of(0)[0])
    assert me["workers"] == [[u, wk.TO_ORE, int(w.w_dep[u]), 0, 0]] and me["train"] == [0, 0]
    assert w.static_info()["worker"]["kinds"]["nains"] == FACTIONS["nains"]["worker"]
    assert w.phase == PHASE_PAUSE
