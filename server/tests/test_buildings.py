"""Bâtiments et chantiers (étape C1, 17/12/2026) : casernes de départ, placement, or au fil du chantier, recrutement lié
à la caserne, bâtiments frappés et détruits par la horde, IA qui rebâtit."""
import math

import numpy as np
import pytest

from app import sim
from app.content import buildings as bld
from app.content.buildings import BARRACKS, BUILD_HP_START, BUILD_R, BUILDINGS
from app.models import ConstructMsg, client_msg

DT = 1.0 / sim.TICK_RATE
CASERNE = BUILDINGS[BARRACKS]


@pytest.fixture
def world():
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    return w


def _spot(w, owner=0, dist=650.0):
    """Un point libre du secteur du commandant, à `dist` px du QG (cherché autour de l'angle de son secteur)."""
    base = w.map.angle((owner + 0.5) / sim.OWNERS)
    for da in np.linspace(0, 0.6, 25):
        for sgn in (1, -1):
            ang = base + sgn * da
            x, y = w.bx + math.cos(ang) * dist, w.by + math.sin(ang) * dist
            if w.can_build(owner, BARRACKS, x, y, sim.KNIGHT) is None:
                return x, y
    raise AssertionError("aucun point libre")


def _run(w, secs):
    for _ in range(int(secs * sim.TICK_RATE)):
        w.step(DT)


def test_content_is_valid():
    assert bld.validate() == []
    assert [b["id"] for b in bld.info()] == ["barracks"]


def test_each_commander_starts_with_a_finished_barracks_per_starting_type(world):
    w = world
    for o in range(sim.OWNERS):
        kinds = set(sim.FACTIONS[w.faction[o]]["start"])
        for k in kinds:
            b = w.barracks_of(o, k)
            assert b >= 0 and w.b_prog[b] == 1.0 and w.b_hp[b] == CASERNE.hp
        assert w.barracks_of(o, sim.KNIGHT, done=False) < 0          # la cavalerie n'est pas dans l'armée de départ


def test_no_barracks_no_recruit(world):
    w = world
    w.gold[0] = 5000
    assert not w.recruit(0, sim.KNIGHT)
    assert w.recruit(0, sim.SWORD)


def test_placement_rules(world):
    w = world
    assert w.can_build(0, BARRACKS, w.bx + 100, w.by, sim.KNIGHT) == "trop près du château"
    assert w.can_build(0, BARRACKS, w.bx + BUILD_R + 300, w.by, sim.KNIGHT) == "trop loin du QG et de vos bâtiments"
    assert w.can_build(0, BARRACKS, *_spot(w), sim.SWORD) == "vous avez déjà une caserne de ce type"
    assert w.can_build(0, BARRACKS, *_spot(w), sim.AXE) == "type d'unité étranger à votre faction"
    ox, oy, ow, oh = w.map.obstacles[0]
    assert w.can_build(0, BARRACKS, ox + ow / 2, oy + oh / 2, sim.KNIGHT) in ("sur un obstacle",
                                                                             "trop loin du QG et de vos bâtiments")
    b = w.barracks_of(0, sim.SWORD)
    assert w.can_build(0, BARRACKS, w.b_x[b] + 20, w.b_y[b], sim.KNIGHT) is not None
    dx, dy, _ = w.dep[0]
    assert w.can_build(0, BARRACKS, dx, dy, sim.KNIGHT) is not None
    assert w.can_build(0, BARRACKS, *_spot(w), sim.KNIGHT) is None


def test_site_is_paid_as_it_rises_and_stops_without_gold(world):
    w = world
    x, y = _spot(w)
    w.gold[0] = 1000.0
    assert w.construct(0, BARRACKS, x, y, sim.KNIGHT)
    b = w.barracks_of(0, sim.KNIGHT, done=False)
    assert b >= 0 and w.barracks_of(0, sim.KNIGHT) < 0
    assert w.b_hp[b] == pytest.approx(CASERNE.hp * BUILD_HP_START)
    assert w.recruit(0, sim.KNIGHT)                                # commandé pendant le chantier...
    paid0 = float(w.gold[0])
    _run(w, CASERNE.build_time / 2)
    assert w.b_prog[b] == pytest.approx(0.5, abs=0.01)
    assert paid0 - w.gold[0] == pytest.approx(CASERNE.cost / 2, abs=2.0)
    assert w.mustering[0, sim.KNIGHT] < 0                          # ... il attend la fin du chantier
    w.gold[0] = 0.0                                                # plus d'or : le chantier s'arrête
    _run(w, 2.0)
    assert w.b_prog[b] == pytest.approx(0.5, abs=0.01) and w.b_stall[b]
    w.gold[0] = 1000.0
    _run(w, CASERNE.build_time / 2 + 0.5)
    assert w.b_prog[b] == 1.0 and not w.b_stall[b] and w.b_hp[b] == pytest.approx(CASERNE.hp)
    assert w.barracks_of(0, sim.KNIGHT) == b
    r = w.mustering[0, sim.KNIGHT]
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
    assert w.barracks_of(0, sim.SWORD, done=False) < 0
    assert any("détruite" in msg["text"] for o, msg in w.private_out if o == 0 and msg["t"] == "notice")
    w.gold[0] = 5000
    assert not w.recruit(0, sim.SWORD)


def test_ai_rebuilds_a_lost_barracks(world):
    w = world
    b = w.barracks_of(1, sim.SWORD)
    w.b_type[b] = -1                                               # caserne perdue
    w.gold[1] = 2000
    _run(w, 1.0)
    nb = w.barracks_of(1, sim.SWORD, done=False)
    assert nb >= 0 and w.b_prog[nb] > 0


def test_buildings_state_and_message():
    w = sim.World(sim.Settings(monsters=0))
    st = w.buildings_state()
    assert st["t"] == "buildings" and len(st["b"]) == sum(len(set(sim.FACTIONS[f]["start"])) for f in w.faction)
    row = st["b"][0]
    assert row[1] == BARRACKS and row[5] == 100 and row[6] == 100 and row[8] == 0
    assert isinstance(client_msg.validate_python({"t": "construct", "b": 0, "x": 10, "y": 20, "kind": 8}), ConstructMsg)
    info = w.static_info()
    assert info["buildings"][0]["id"] == "barracks" and info["build_r"] == BUILD_R
