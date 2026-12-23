"""Atelier et recherches (étape C4, 18/12/2026) : il faut un atelier terminé, une recherche à la fois payée au fil de
l'avancement (arrêtée sans or, en attente sans atelier), prérequis, abandon ; effets (dégâts infligés et reçus par
groupe, bâtiments, tours, charges des ouvriers) ; IA riche qui bâtit son atelier et cherche ; messages."""
import math

import numpy as np
import pytest

from app import sim
from app.content import research as rs
from app.content.buildings import BUILDINGS, TOWER, WORKSHOP
from app.content.research import RESEARCH, RESEARCH_INDEX
from app.models import ResearchMsg, client_msg

DT = 1.0 / sim.TICK_RATE
SHOP = BUILDINGS[WORKSHOP]
FORGE, STEEL, MAIL = RESEARCH_INDEX["forge"], RESEARCH_INDEX["steel"], RESEARCH_INDEX["mail"]


@pytest.fixture
def world():
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    return w


def _spot(w, btype, owner=0, dist=420.0):
    """Un point libre du secteur du commandant, à `dist` px du QG."""
    base = w.map.angle((owner + 0.5) / sim.OWNERS)
    for da in np.linspace(0, 0.8, 33):
        for sgn in (1, -1):
            ang = base + sgn * da
            x, y = w.bx + math.cos(ang) * dist, w.by + math.sin(ang) * dist
            if w.can_build(owner, btype, x, y) is None:
                return x, y
    raise AssertionError("aucun point libre")


def _shop(w, owner=0, done=True):
    b = w._add_building(WORKSHOP, owner, *_spot(w, WORKSHOP, owner), done=done)
    assert b >= 0
    return b


def _run(w, secs):
    for _ in range(int(round(secs * sim.TICK_RATE))):
        w.step(DT)


def _notices(w, owner=0):
    return [m["text"] for o, m in w.private_out if o == owner and m["t"] == "notice"]


def test_content_is_valid():
    assert rs.validate() == []
    groups = sim.RES_GROUPS
    for g in groups.values():                                     # jamais les monstres ni le héros
        assert not g[sim.HERO] and not g[sim.ORC] and not g[sim.RAT]
    assert groups["melee"][sim.SWORD] and groups["ranged"][sim.ARCHER] and groups["zone"][sim.MAGE]
    assert not groups["ranged"][sim.MAGE] and groups["all"][sim.MAGE]


def test_research_needs_a_finished_workshop(world):
    w = world
    w.gold[0] = 5000
    assert w.can_research(0, FORGE) == "il faut un atelier terminé"
    assert not w.research(0, FORGE)
    assert any("atelier" in t for t in _notices(w))
    b = _shop(w, done=False)
    assert w.can_research(0, FORGE) == "il faut un atelier terminé"   # chantier pas fini
    w.b_prog[b] = 1.0
    assert w.can_research(0, FORGE) is None


def test_workshop_limit_is_one(world):
    w = world
    w.gold[0] = 5000
    _shop(w, done=False)
    x, y = _spot(w, TOWER, 0, 600.0)
    assert w.can_build(0, WORKSHOP, x, y) == "vous avez déjà 1 bâtiments de ce type"


def test_research_is_paid_as_it_goes_stops_without_gold_and_ends(world):
    w = world
    _shop(w)
    r = RESEARCH[FORGE]
    w.gold[0] = r.cost / 2                                        # de quoi payer la moitié
    assert w.research(0, FORGE)
    _run(w, r.time / 4)
    assert abs(w.gold[0] - r.cost / 4) < 1.0 and abs(w.res_prog[0] - 0.25) < 0.01 and w.res_stall[0] == 0
    _run(w, r.time / 2)                                           # l'or manque à mi-chemin
    assert w.res_stall[0] == 1 and abs(w.res_prog[0] - 0.5) < 0.01 and w.gold[0] < 1.0
    assert w.research_state(0) == {"cur": FORGE, "prog": int(100 * w.res_prog[0]), "stall": 1, "done": [],
                                   "shop": True}
    w.gold[0] = r.cost                                            # l'or revient : elle reprend et finit
    _run(w, r.time / 2 + 0.2)
    assert w.res_done[0, FORGE] and w.res_cur[0] == -1 and w.research_state(0)["done"] == [FORGE]
    assert abs(w.gold[0] - r.cost / 2) < 1.0                      # prix total payé une seule fois
    assert any(r.name in t for t in _notices(w))
    assert w.res_atk[0, sim.SWORD] == pytest.approx(1.1) and w.res_atk[1, sim.SWORD] == 1.0   # pour lui seul
    assert w.res_atk[0, sim.ARCHER] == 1.0


def test_one_at_a_time_prerequisites_and_cancel(world):
    w = world
    _shop(w)
    w.gold[0] = 10_000
    assert w.can_research(0, STEEL) == "il faut d'abord « Forge »"
    assert w.research(0, FORGE)
    assert w.can_research(0, MAIL) == "une recherche est déjà en cours"
    assert w.can_research(0, FORGE) == "elle est déjà en cours"
    _run(w, 5.0)
    assert w.research(0, -1)                                     # abandon : l'avancement est perdu
    assert w.res_cur[0] == -1 and w.res_prog[0] == 0.0 and not w.research(0, -1)
    assert w.research(0, FORGE)
    _run(w, RESEARCH[FORGE].time + 0.2)
    assert w.can_research(0, FORGE) == "elle est déjà faite"
    assert w.can_research(0, STEEL) is None


def test_research_waits_while_the_workshop_is_down(world):
    w = world
    b = _shop(w)
    w.gold[0] = 10_000
    w.research(0, MAIL)
    _run(w, 10.0)
    prog = float(w.res_prog[0])
    w.b_type[b] = -1                                              # atelier détruit
    w.b_version += 1
    _run(w, 5.0)
    assert w.res_stall[0] == 2 and w.res_prog[0] == pytest.approx(prog) and w.res_cur[0] == MAIL
    _shop(w)                                                      # rebâti : elle reprend où elle en était
    _run(w, 1.0)
    assert w.res_stall[0] == 0 and w.res_prog[0] > prog


def _with(researches, owner=0):
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0                       # (pas d'IA qui rachète ou recrute pour lui)
    for rid in researches:
        w.res_done[owner, RESEARCH_INDEX[rid]] = True
    w._research_tables()
    return w


def _pinned(w, secs, units):
    pos = {int(u): (float(w.x[u]), float(w.y[u])) for u in units}
    for _ in range(int(secs * sim.TICK_RATE)):
        w.step(DT)
        for u, (px, py) in pos.items():
            w.x[u], w.y[u] = px, py


def _melee(researches):
    """Orcs immortels collés aux épéistes du commandant 0 pendant 2 s : (PV ôtés aux orcs, PV perdus par ses
    soldats)."""
    w = _with(researches)
    sold = np.flatnonzero(w.alive & (w.team == 0) & (w.kind == sim.SWORD) & (w.reg_owner[w.reg] == 0))
    s = sold[len(sold) // 2]
    out = np.array([w.x[s] - w.bx, w.y[s] - w.by]) / math.hypot(w.x[s] - w.bx, w.y[s] - w.by)
    orcs = [w._spawn(1, sim.ORC, w.x[s] + out[0] * 26 + 14 * k, w.y[s] + out[1] * 26 - 14 * k) for k in (-1, 0, 1)]
    w.hp[orcs] = 1e9
    mine = np.flatnonzero(w.alive & (w.team == 0) & (w.reg_owner[w.reg] == 0))   # ses soldats au départ
    hp0 = float(w.hp[mine].sum())
    _pinned(w, 2.0, orcs)
    assert w.alive[orcs].all() and w.alive[mine].all()
    return 1e9 * 3 - float(w.hp[orcs].sum()), hp0 - float(w.hp[mine].sum())


def test_forge_and_armour_change_the_damage_of_that_commanders_soldiers():
    dealt0, taken0 = _melee([])
    assert dealt0 > 0 and taken0 > 0
    melee, _ = _melee(["forge", "steel"])                         # mêlée x 1,1 x 1,1 (les tireurs voisins : x 1)
    assert 1.05 < melee / dealt0 <= 1.21 + 1e-6
    t = _with(["fletching", "composite", "grimoires"]).res_atk[0]   # tireurs x 1,21, tireurs de zone x 1,15
    assert t[sim.ARCHER] == pytest.approx(1.21) and t[sim.MAGE] == pytest.approx(1.15) and t[sim.SWORD] == 1.0
    _, taken = _melee(["mail"])
    assert taken / taken0 == pytest.approx(0.9, rel=0.02)


def test_masonry_ballistics_and_prospecting():
    # maçonnerie : un tiers de dégâts en moins sur ses bâtiments
    loss = []
    for res in ([], ["masonry"]):
        w = _with(res)
        b = w.barracks_of(0, sim.SWORD)
        orcs = [w._spawn(1, sim.ORC, w.b_x[b] + 30 * math.cos(i), w.b_y[b] + 30 * math.sin(i)) for i in range(6)]
        w.hp[orcs] = 1e9
        hp0 = float(w.b_hp[b])
        _pinned(w, 1.0, orcs)
        loss.append(hp0 - float(w.b_hp[b]))
    assert loss[0] > 0 and loss[1] / loss[0] == pytest.approx(2 / 3, rel=1e-3)
    # balistique : +25 % de dégâts de ses tours
    dealt = []
    for res in ([], ["ballistics"]):
        w = _with(res)
        x, y = _spot(w, TOWER, 0, 650.0)
        w._add_building(TOWER, 0, x, y, done=True)
        u = np.array([x - w.bx, y - w.by]) / math.hypot(x - w.bx, y - w.by)
        m = w._spawn(1, sim.ORC, x + u[0] * 200, y + u[1] * 200)
        w.hp[m] = 1e9
        w._shots = []
        _pinned(w, BUILDINGS[TOWER].period * 3, [m])
        shots = int((np.concatenate(w._shots)[:, 0] > sim.TOWER_SHOT - 1024).sum())
        dealt.append((1e9 - float(w.hp[m]), shots))
    # (les soldats voisins frappent aussi l'orc, autant dans les deux mondes : seule la part de la tour change)
    (d0, n0), (d1, n1) = dealt
    assert n0 == n1 >= 3 and d1 - d0 == pytest.approx(0.25 * BUILDINGS[TOWER].damage * n0, rel=1e-3)
    # prospection : +20 % d'or par charge de ses ouvriers
    gain = []
    for res in ([], ["prospecting"]):
        w = _with(res)
        w.gold[0] = 0.0
        u = w._new_worker(0)
        assert w.order_workers(0, [u], "mine", 0) == 1
        for _ in range(60 * sim.TICK_RATE):
            w.step(DT)
            if w.gold[0] > 0:                                     # une charge livrée au QG
                break
        gain.append(float(w.gold[0]))
    assert gain[0] > 0 and gain[1] / gain[0] == pytest.approx(1.2, rel=1e-3)


def test_rich_ai_builds_a_workshop_and_researches():
    w = sim.World(sim.Settings(monsters=0, workers=6))
    w.vacant, w.guards[:] = [[] for _ in range(sim.OWNERS)], sim.AI_GUARDS   # réserves et garde du QG déjà là
    w.gold[:] = 20_000.0
    # (l'atelier vient après les tours, et des ouvriers doivent s'y rendre)
    _run(w, SHOP.build_time + 45.0)
    for o in range(sim.OWNERS):
        assert w.has_workshop(o)
        assert w.res_cur[o] == RESEARCH_INDEX[rs.AI_RESEARCH[0]] or w.res_done[o].any()


def test_messages():
    w = sim.World(sim.Settings(monsters=0))
    assert isinstance(client_msg.validate_python({"t": "research", "r": 3}), ResearchMsg)
    assert isinstance(client_msg.validate_python({"t": "research", "r": -1}), ResearchMsg)
    info = w.static_info()
    assert [r["id"] for r in info["research"]] == [r.id for r in RESEARCH]
    assert info["research"][STEEL]["requires"] == FORGE
    assert w.player_state(0)["research"] == {"cur": -1, "prog": 0, "stall": 0, "done": [], "shop": False}
