"""Bâtiments et chantiers (étape C1, 17/12/2026) : casernes de départ, placement, or au fil du chantier, recrutement lié
à la caserne, bâtiments frappés et détruits par la horde, IA qui rebâtit. Tours (étape C2) : tir, butin, limite, IA.
Palissades (étape C3) : tracé en tronçons, mur pour les monstres au sol, coût de flux, destruction."""
import math

import numpy as np
import pytest

from app import sim
from app.content import buildings as bld
from app.content import workers as wk
from app.content.buildings import BARRACKS, BUILD_HP_START, BUILD_R, BUILDINGS, PALISADE, TOWER
from app.content.scores import TOWER_SRC
from app.models import ConstructMsg, client_msg

DT = 1.0 / sim.TICK_RATE
CASERNE = BUILDINGS[BARRACKS]
MELEE, RANGE = 0, 1                 # modèles de caserne du Royaume (content/halls.py)


@pytest.fixture
def world():
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    return w


def _spot(w, owner=0, dist=650.0):
    """Un point libre du secteur du commandant, à `dist` px du QG (cherché autour de l'angle de son secteur)."""
    base = w.map.angle((owner + 0.5) / sim.OWNERS)
    for da in np.linspace(0, 1.0, 41):
        for sgn in (1, -1):
            ang = base + sgn * da
            x, y = w.bx + math.cos(ang) * dist, w.by + math.sin(ang) * dist
            if w.can_build(owner, BARRACKS, x, y, MELEE) is None:
                return x, y
    raise AssertionError("aucun point libre")


def _run(w, secs):
    for _ in range(int(secs * sim.TICK_RATE)):
        w.step(DT)


def _crew(w, owner=0, n=1):
    """n ouvriers de ce commandant, libres (ils ne rapportent pas d'or : les comptes restent simples)."""
    crew = [w._new_worker(owner) for _ in range(n)]
    assert w.order_workers(owner, crew, "stop") == n
    return crew


def _until(w, cond, limit=60.0):
    for _ in range(int(limit * sim.TICK_RATE)):
        if cond():
            return
        w.step(DT)
    raise AssertionError("condition jamais remplie")


def test_content_is_valid():
    assert bld.validate() == []
    assert [b["id"] for b in bld.info()] == ["barracks", "tower", "palisade", "workshop", "barricade", "wall", "gate"]


def _sites(w, owner=0):
    """Casernes de ce commandant, chantiers compris."""
    return np.flatnonzero((w.b_type == BARRACKS) & (w.b_owner == owner)).tolist()


def test_prebuilt_barracks_train_the_whole_roster(world):
    w = world                                                      # (PREBUILT=1 : réglage des tests)
    for o in range(sim.OWNERS):
        assert len(_sites(w, o)) == 2
        for k in sim.FACTIONS[w.faction[o]]["roster"]:
            b = w.barracks_of(o, k)
            assert b >= 0 and w.b_prog[b] == 1.0 and w.b_hp[b] == CASERNE.hp


def test_no_barracks_no_recruit(world):
    w = world
    w.gold[0] = 5000
    assert not w.recruit(0, sim.AXE)                               # troupe d'une autre faction
    assert w.recruit(0, sim.SWORD)
    w._free_building(w.barracks_of(0, sim.MAGE))
    assert not w.recruit(0, sim.MAGE) and not w.recruit(0, sim.ARCHER) and w.recruit(0, sim.SWORD)


def test_placement_rules(world):
    w = world
    assert w.can_build(0, BARRACKS, w.bx + 100, w.by, MELEE) == "trop près du château"
    assert w.can_build(0, BARRACKS, w.bx + BUILD_R + 300, w.by, MELEE) == "trop loin du QG et de vos bâtiments"
    assert w.barracks_of(0, sim.SWORD) >= 0
    assert w.can_build(0, BARRACKS, *_spot(w), MELEE) is None      # plusieurs casernes du même modèle : permis
    assert w.can_build(0, BARRACKS, *_spot(w), 2) == "caserne étrangère à votre faction"
    assert w.can_build(0, BARRACKS, *_spot(w)) == "caserne étrangère à votre faction"      # sans modèle
    ox, oy, ow, oh = w.map.obstacles[0]
    assert w.can_build(0, BARRACKS, ox + ow / 2, oy + oh / 2, MELEE) in ("sur un obstacle",
                                                                        "trop loin du QG et de vos bâtiments")
    b = w.barracks_of(0, sim.SWORD)
    assert w.can_build(0, BARRACKS, w.b_x[b] + 20, w.b_y[b], MELEE) is not None
    dx, dy, _ = w.dep[0]
    assert w.can_build(0, BARRACKS, dx, dy, MELEE) is not None
    assert w.can_build(0, BARRACKS, *_spot(w), RANGE) is None


def test_site_is_paid_as_it_rises_and_stops_without_gold(world):
    w = world
    for old in _sites(w):
        w._free_building(old)
    x, y = _spot(w)
    w.gold[0] = 1000.0
    crew = _crew(w)
    assert w.construct(0, BARRACKS, x, y, MELEE, crew)
    (b,) = _sites(w)
    assert w.barracks_of(0, sim.SPEAR) < 0
    assert w.b_hp[b] == pytest.approx(CASERNE.hp * BUILD_HP_START)
    paid0 = float(w.gold[0])
    _run(w, 0.5)
    assert w.b_prog[b] == 0.0 and w.gold[0] == paid0               # rien de payé tant que l'ouvrier est en chemin
    _until(w, lambda: w.w_task[crew[0]] == wk.BUILDING)
    _run(w, CASERNE.build_time / 2)
    assert w.b_prog[b] == pytest.approx(0.5, abs=0.01)
    assert paid0 - w.gold[0] == pytest.approx(CASERNE.cost / 2, abs=2.0)
    assert not w.recruit(0, sim.SPEAR)                             # pas de recrue avant la fin du chantier
    w.gold[0] = 0.0                                                # plus d'or : le chantier s'arrête
    _run(w, 2.0)
    assert w.b_prog[b] == pytest.approx(0.5, abs=0.01) and w.b_stall[b] == 1
    w.gold[0] = 1000.0
    _run(w, CASERNE.build_time / 2 + 0.5)
    assert w.b_prog[b] == 1.0 and not w.b_stall[b] and w.b_hp[b] == pytest.approx(CASERNE.hp)
    assert w.barracks_of(0, sim.SPEAR) == b and w.b_tier[b] == 1
    assert w.recruit(0, sim.SPEAR) and not w.recruit(0, sim.SWORD)  # niveau 1 : les lanciers seulement
    w.step(DT)
    r = w.b_reg[b]
    assert r >= 0 and tuple(w.reg_door[r]) == (pytest.approx(x), pytest.approx(y))   # les recrues sortent de sa porte


def test_monsters_destroy_a_building_and_its_type_can_no_longer_be_recruited(world):
    w = world
    b = w.barracks_of(0, sim.SWORD)
    for i in range(12):                                            # des orcs immortels collés à la caserne
        m = w._spawn(1, sim.ORC, w.b_x[b] + 30 * math.cos(i), w.b_y[b] + 30 * math.sin(i))
        w.hp[m] = 1e9
    hp0 = float(w.b_hp[b])
    _run(w, 1.0)
    assert w.b_hp[b] < hp0
    w.b_hp[b] = 1.0
    _run(w, 0.5)
    assert b not in _sites(w)
    notices = [msg["text"] for o, msg in w.private_out if o == 0 and msg["t"] == "notice"]
    assert any("Bâtiment détruit : Caserne" in t for t in notices)
    w.gold[0] = 5000
    assert not w.recruit(0, sim.SWORD)


def test_ai_rebuilds_a_lost_barracks():
    w = sim.World(sim.Settings(monsters=0, workers=4))
    b = w.barracks_of(1, sim.SWORD)
    w._free_building(b)                                            # caserne perdue
    w.gold[1] = 2000
    _run(w, 1.0)
    assert len(_sites(w, 1)) == 2 and w.barracks_of(1, sim.SPEAR) < 0
    _until(w, lambda: w.barracks_of(1, sim.SPEAR) >= 0)            # ses ouvriers la bâtissent jusqu'au bout


def test_buildings_state_and_message():
    w = sim.World(sim.Settings(monsters=0))
    st = w.buildings_state()
    assert st["t"] == "buildings" and len(st["b"]) == 2 * sim.OWNERS
    row = st["b"][0]
    assert row[1] == BARRACKS and row[5] == 100 and row[6] == 100 and row[8] == 0
    assert row[7] == MELEE and row[10:] == [3, -1]                 # modèle, niveau, pas d'amélioration en cours
    msg = {"t": "construct", "u": [7], "b": 0, "x": 10, "y": 20, "kind": 1}
    assert isinstance(client_msg.validate_python(msg), ConstructMsg)
    info = w.static_info()
    assert info["buildings"][0]["id"] == "barracks" and info["build_r"] == BUILD_R


# ---------------------------------------------------------------------------------------------- tours (étape C2)
TOUR = BUILDINGS[TOWER]


def _tower(w, owner=0, dist=650.0):
    x, y = _spot(w, owner, dist)
    b = w._add_building(TOWER, owner, x, y, done=True)
    assert b >= 0
    return b, x, y


def _run_pinned(w, secs, units):
    """Comme _run, mais ces monstres restent sur place (ils marcheraient vers le QG)."""
    pos = {int(u): (float(w.x[u]), float(w.y[u])) for u in units}
    for _ in range(int(secs * sim.TICK_RATE)):
        w.step(DT)
        for u, (px, py) in pos.items():
            if w.alive[u] and w.team[u] == 1:                      # (place reprise par une recrue : on la laisse)
                w.x[u], w.y[u] = px, py


def test_tower_shoots_the_nearest_monster_in_reach_and_earns_its_loot(world):
    w = world
    b, x, y = _tower(w)
    ux, uy = (x - w.bx) / math.hypot(x - w.bx, y - w.by), (y - w.by) / math.hypot(x - w.bx, y - w.by)
    d = TOUR.reach - 40                                            # vers l'extérieur : loin des tirs de la ligne
    near = w._spawn(1, sim.RAT, x + ux * d, y + uy * d)            # dans la portée
    far = w._spawn(1, sim.RAT, x + ux * (TOUR.reach + 200), y + uy * (TOUR.reach + 200))   # hors de portée
    hp0 = float(w.hp[far])
    gold0 = float(w.gold[0])
    _run_pinned(w, TOUR.period * 3, [near, far])
    assert w.kills == 1                                            # le rat à portée est tué (sa place est reprise)
    assert w.alive[far] and w.team[far] == 1 and w.hp[far] == hp0  # jamais touché hors de portée
    assert w.gold[0] > gold0 and round(w.scores.kills[0, TOWER_SRC]) == 1             # butin à son commandant


def test_tower_shots_are_visible_and_rate_limited(world):
    w = world
    b, x, y = _tower(w)
    m = w._spawn(1, sim.ORC, x + 100, y)
    w.hp[m] = 1e9
    w._shots = []
    _run_pinned(w, TOUR.period * 5 + 0.01, [m])
    shots = np.concatenate(w._shots) if w._shots else np.zeros((0, 3))
    mine = shots[shots[:, 0] == sim.TOWER_SHOT - b]
    assert 5 <= len(mine) <= 6                                     # un tir par période
    assert abs(mine[0, 1] - w.x[m]) < 2 and abs(mine[0, 2] - w.y[m]) < 2


def test_tower_under_construction_does_not_shoot(world):
    w = world
    x, y = _spot(w)
    b = w._add_building(TOWER, 0, x, y)
    w.gold[0] = 0.0                                                # chantier arrêté
    m = w._spawn(1, sim.ORC, x + 100, y)
    w.hp[m] = 1e9
    w._shots = []
    _run_pinned(w, 3.0, [m])
    shots = np.concatenate(w._shots) if w._shots else np.zeros((0, 3))
    assert w.b_prog[b] < 1.0 and not (shots[:, 0] == sim.TOWER_SHOT - b).any()


def test_tower_limit_per_commander(world):
    w = world
    w.gold[0] = 1e6
    for _ in range(TOUR.limit):
        _tower(w, dist=500.0 + 60 * _)
    x, y = _spot(w, dist=820.0)
    assert w.can_build(0, TOWER, x, y) == f"vous avez déjà {TOUR.limit} bâtiments de ce type"
    assert w.can_build(1, TOWER, *_spot(w, 1, 650.0)) is None     # la limite est par commandant


def test_rich_ai_builds_towers():
    w = sim.World(sim.Settings(monsters=0, workers=6))
    w.vacant, w.guards[:] = [[] for _ in range(sim.OWNERS)], sim.AI_GUARDS   # réserves et garde du QG déjà là
    w.gold[:] = 20_000.0
    _run(w, 60.0)
    n = [int(((w.b_type == TOWER) & (w.b_owner == o)).sum()) for o in range(sim.OWNERS)]
    assert n == [sim.AI_TOWERS] * sim.OWNERS
    assert (w.b_prog[w.b_type == TOWER] >= 1.0).all()              # et ses ouvriers les ont finies


# ------------------------------------------------------------------------------------------ palissades (étape C3)
PAL = BUILDINGS[PALISADE]


def _wall(w, owner=0, dist=760.0, half=320.0, done=True):
    """Palissade en travers du secteur, à `dist` px du QG : (tronçons, centre, direction vers l'extérieur)."""
    cx, cy = _spot(w, owner, dist)
    ux, uy = (cx - w.bx) / math.hypot(cx - w.bx, cy - w.by), (cy - w.by) / math.hypot(cx - w.bx, cy - w.by)
    w.gold[owner] = 1e6
    crew = _crew(w, owner, 1 if done else 20)
    n = w.construct_wall(owner, PALISADE, cx + uy * half, cy - ux * half, cx - uy * half, cy + ux * half, crew)
    assert n > 0
    segs = np.flatnonzero((w.b_type == PALISADE) & (w.b_owner == owner))
    if done:
        w.b_prog[segs] = 1.0
        w.b_hp[segs] = PAL.hp
        w.b_version += 1
        w.alive[crew] = False                                      # (pas de proie qui attire les monstres du test)
    return n, segs, (cx, cy), (ux, uy)


def test_wall_is_cut_into_touching_segments(world):
    w = world
    w.gold[0] = 1e6
    n, segs, (cx, cy), _ = _wall(w, done=False)
    assert n == len(segs) == round(640 / (2 * PAL.radius))
    xs, ys = w.b_x[segs], w.b_y[segs]
    gaps = np.hypot(np.diff(xs), np.diff(ys))
    assert np.allclose(gaps, 2 * PAL.radius)                       # jointifs
    assert np.allclose(w.b_ang[segs], w.b_ang[segs[0]])
    gold0 = float(w.gold[0])
    _until(w, lambda: (w.b_prog[segs] >= 1.0).all())
    assert gold0 - w.gold[0] == pytest.approx(PAL.cost * n, rel=0.01)   # payé au fil du chantier
    crew = w.workers_of(0).tolist()
    assert w.construct_wall(0, PALISADE, 40, w.h - 40, 400, w.h - 40, crew) == 0   # loin du QG : refusé


def test_finished_wall_stops_ground_monsters_but_not_fliers(world):
    w = world
    n, segs, (cx, cy), (ux, uy) = _wall(w)
    side = lambda u: (w.x[u] - cx) * ux + (w.y[u] - cy) * uy    # noqa: E731 (> 0 : dehors)
    orc = w._spawn(1, sim.ORC, cx + ux * 120, cy + uy * 120)
    w.hp[orc] = 1e9
    bat = w._spawn(1, sim.BAT, cx + ux * 120, cy + uy * 120)
    _run(w, 8.0)
    assert side(orc) > 0                                           # toujours dehors (il longe, cherche une ouverture)
    assert side(bat) < 0                                           # le volant passe par-dessus


def test_a_monster_against_the_wall_hits_it(world):
    w = world
    n, segs, (cx, cy), (ux, uy) = _wall(w)
    mid = segs[len(segs) // 2]
    orc = w._spawn(1, sim.ORC, w.b_x[mid] + ux * 20, w.b_y[mid] + uy * 20)
    mons = np.array([orc])
    assert w._building_targets(mons, np.array([True]))[0] == mid
    hp0 = float(w.b_hp[mid])
    w._hit_buildings(np.array([mid]), mons, 1.0)
    assert w.b_hp[mid] < hp0


def test_wall_raises_the_flow_cost_and_stops_blocking_once_destroyed(world):
    w = world
    n, segs, (cx, cy), (ux, uy) = _wall(w)
    w._update_walls()
    assert w.cost[int(cx // sim.CELL), int(cy // sim.CELL)] == sim.PALISADE_COST
    assert w.wall_occ.any()
    w.b_hp[segs] = 0.0
    w._hit_buildings(np.full(0, -1, dtype=np.int64), np.zeros(0, dtype=np.int64), DT)
    assert not (w.b_type == PALISADE).any()
    w._update_walls()
    assert not w.wall_occ.any() and (w.cost == w.base_cost).all()


def test_construct_message_accepts_a_wall():
    m = client_msg.validate_python({"t": "construct", "u": [7], "b": PALISADE, "x": 10, "y": 20, "x2": 300, "y2": 40})
    assert isinstance(m, ConstructMsg) and m.x2 == 300 and m.y2 == 40


def test_destroyed_barracks_refunds_its_queue(world):
    w = world
    w.gold[0] = 1000
    assert w.recruit(0, sim.SWORD) and w.recruit(0, sim.SWORD)
    gold = float(w.gold[0])
    b = w.barracks_of(0, sim.SWORD)
    w.b_hp[b] = 0.0
    w._hit_buildings(np.array([], dtype=np.int64), np.array([], dtype=np.int64), DT)
    assert w.queued(0) == 0
    assert w.gold[0] == pytest.approx(gold + 2 * sim.REG_COST[sim.SWORD])


def test_cancel_recruit_refunds_one_and_shrinks_the_queue(world):
    w = world
    w.gold[0] = 1000
    assert w.recruit(0, sim.SWORD) and w.recruit(0, sim.SWORD)
    gold = float(w.gold[0])
    b = w.barracks_of(0, sim.SWORD)
    assert w.cancel_recruit(0, b, 0)
    assert w.b_queue[b] == [sim.SWORD]
    assert w.gold[0] == pytest.approx(gold + sim.REG_COST[sim.SWORD])
    assert not w.cancel_recruit(0, b, 5) and not w.cancel_recruit(0, b, -1)   # rien à annuler


def test_recruit_always_appears_even_if_its_spot_is_taken(world):
    w = world
    w.gold[0] = 1000
    slot = w._slot(0, sim.SWORD)
    mx, my, face = sim._muster(0, slot, w.map)
    r0 = w._new_regiment(0, sim.SWORD, mx, my, face)               # un régiment qui reste planté sur la place d'armes
    assert r0 >= 0
    assert w.recruit(0, sim.SWORD)
    _run(w, 0.5)
    assert w.queued(0) == 0                                        # la recrue est sortie, sans attendre
    r = w.b_reg[w.barracks_of(0, sim.SWORD)]
    assert r >= 0 and r != r0
    assert math.hypot(w.reg_cx[r] - w.reg_cx[r0], w.reg_cy[r] - w.reg_cy[r0]) >= sim.MUSTER_CLEAR


def test_cancel_recruit_message():
    m = client_msg.validate_python({"t": "cancel_recruit", "b": 3, "i": 0})
    assert (m.b, m.i) == (3, 0)
