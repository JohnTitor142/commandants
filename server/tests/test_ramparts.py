"""Murailles et portes (content/ramparts.py) : amélioration d'une palissade, chemin de ronde, hauteur, portes."""
import math

import numpy as np
import pytest

from app import sim
from app.content import ramparts as rmp
from app.content.buildings import BARRACKS, BUILDINGS, GATE, PALISADE, WALL
from app.models import client_msg

DT = 1.0 / sim.TICK_RATE
Y = 600.0                          # le mur est au nord du QG de la carte des tests (480, 1600)


def _regs(w, kind, owner=0):
    return np.flatnonzero((w.reg_owner == owner) & (w.reg_kind == kind) & (w.reg_state == sim.REG_LINE)).tolist()


@pytest.fixture
def world():
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    w.gold[:] = 5000.0
    for r in range(len(w.reg_state)):                        # un seul régiment d'archers sur le terrain
        if r != _regs(w, sim.ARCHER)[0]:
            w.alive[(w.team == 0) & (w.reg == r)] = False
    return w


def _wall(w, x0=1200.0, n=11, y=Y, btype=WALL, ang=0.0, owner=0):
    out = []
    for i in range(n):
        x, dy = x0 + math.cos(ang) * 32 * i, math.sin(ang) * 32 * i
        b = w._add_building(btype, owner, x, y + dy, done=True)
        w.b_ang[b] = ang
        out.append(b)
    w.ramparts.refresh()
    return out


def _put(w, r, x, y, face=-math.pi / 2):
    """Le régiment au complet, en ligne, à cet endroit."""
    w.reg_cx[r] = w.reg_tx[r] = x
    w.reg_cy[r] = w.reg_ty[r] = y
    w.reg_face[r] = w.reg_tface[r] = face
    w.reg_moving[r] = False
    u = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
    lx, ly = sim.slot_offsets(np.full(len(u), int(w.reg_form[r])), np.full(len(u), int(w.reg_files[r])),
                              np.full(len(u), len(u)), w.slot[u], sim.SPACING)
    w.x[u] = x + lx * math.cos(face) - ly * math.sin(face)
    w.y[u] = y + lx * math.sin(face) + ly * math.cos(face)
    return u


def _run(w, secs, cond=None):
    for _ in range(int(secs * sim.TICK_RATE)):
        w.step(DT)
        if cond and cond():
            return True
    return False


def _monster(w, x, y, kind=sim.ORC):
    before = w.alive.copy()
    w._spawn_monsters(1)
    m = int(np.flatnonzero(w.alive & ~before & (w.team == 1))[0])
    w.x[m], w.y[m], w.kind[m] = x, y, kind
    w.hp[m] = w.ks[kind, sim.HP]
    return m


def test_constants_match_the_simulation():
    assert (rmp.CELL, rmp.OCELL, rmp.PAD) == (sim.CELL, sim.OCELL, sim._BR)
    assert sim.REG_LINE == 0


def test_a_palisade_becomes_a_wall_then_a_gate(world):
    w = world
    p = _wall(w, n=6, btype=PALISADE)
    w.b_hp[p] /= 2
    gold = w.gold[0]
    assert w.ramparts.order(0, p[2], "raise") and w.gold[0] == gold - 6 * BUILDINGS[WALL].cost
    assert not w.ramparts.order(0, p[2], "raise")                     # déjà en travaux
    _run(w, rmp.WALL_TIME + 0.2)
    assert (w.b_type[p] == WALL).all() and w.b_hp[p[0]] == pytest.approx(BUILDINGS[WALL].hp / 2)
    _, _, nx, ny = w.ramparts._axes(np.array(p))
    assert ((w.b_x[p] - w.bx) * nx + (w.b_y[p] - w.by) * ny > 0).all()        # l'extérieur tourne le dos au château
    assert w.ramparts.order(0, p[0], "gate")                         # un bout : la porte prend les deux suivants
    row = next(r for r in w.buildings_state()["b"] if r[0] == p[1])
    assert row[11] == 0 and row[12:] == [0, w.ramparts.gate[p[0]]]
    _run(w, rmp.GATE_TIME + 0.2)
    assert (w.b_type[p[:3]] == GATE).all() and (w.b_type[p[3:]] == WALL).all()
    assert w.ramparts.open[p[:3]].all()                              # neuve, elle est ouverte
    assert next(r for r in w.buildings_state()["b"] if r[0] == p[1])[12] == 2


def test_raise_as_far_as_gold_goes_and_cancel_refunds(world):
    w = world
    p = _wall(w, n=6, btype=PALISADE)
    w.gold[0] = 2.5 * BUILDINGS[WALL].cost
    assert w.ramparts.raise_wall(0, p[3]) == 2 and w.b_up[p[3]] == 0.0
    assert w.ramparts.order(0, p[3], "cancel") and w.gold[0] == pytest.approx(2.5 * BUILDINGS[WALL].cost)
    assert (w.b_up[p] < 0).all()
    assert w.ramparts.raise_wall(0, p[3], whole=False) == 1
    assert not w.ramparts.order(1, p[3], "cancel")                   # pas à lui


def test_a_gate_needs_three_aligned_segments(world):
    w = world
    assert not w.ramparts.pierce(0, _wall(w, n=2)[0])
    assert not (w.b_up >= 0).any()


def test_can_build_on_the_path_of_the_horde_but_never_a_wall_directly(world):
    w = sim.World(sim.Settings(monsters=0, map="grand-carrefour"))
    pts, _ = w.map.paths[0]
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    w._add_building(BARRACKS, 0, bx + 330, by, done=True)            # (le chemin s'arrête au bord de la zone du QG)
    spots = [(ax + (bx - ax) * t, ay + (by - ay) * t) for t in np.linspace(0, 1, 60)]
    ok = [s for s in spots if w.can_build(0, PALISADE, *s) is None]
    assert ok and not any(w._ai_can_build(0, sim.TOWER, *s) for s in spots)
    assert "améliorant" in w.can_build(0, WALL, *ok[0])


def test_soldiers_climb_from_the_inside_and_gain_height(world):
    w = world
    _wall(w)
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, 1360, Y + 150)
    w.order_line(0, [r], 1360, Y + 3, 1360, Y + 3)                    # un clic sur le mur
    assert w.reg_tface[r] == pytest.approx(-math.pi / 2) and w.reg_tfiles[r] == math.ceil(len(u) / 2)
    _run(w, 12)
    on = w._on_high(w.x[u], w.y[u])
    assert on.mean() > 0.95
    assert (w.y[u] > Y - rmp.FACE_OUT).all()                         # personne dehors


def test_wall_troops_shoot_farther(world):
    w = world
    _wall(w)
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, 1360, Y - rmp.FRONT)
    w.reg_files[r] = w.reg_tfiles[r] = 20
    _put(w, r, 1360, Y - rmp.FRONT)
    reach = w.ks[sim.ARCHER, sim.REACH]
    m = _monster(w, 1360, Y - rmp.FRONT - reach * 1.15)
    w.ks[sim.ORC, sim.SPEED] = 0.0
    hp = w.hp[m]
    _run(w, 1)
    assert w.hp[m] < hp and len(u)


def test_melee_outside_hits_the_wall_not_the_men_on_it(world):
    w = world
    p = _wall(w)
    r = _regs(w, sim.ARCHER)[0]
    w.reg_files[r] = w.reg_tfiles[r] = 20
    u = _put(w, r, 1360, Y - rmp.FRONT)
    w.ks[sim.ARCHER, sim.DPS] = 0.0
    m = _monster(w, 1360, Y - 40)
    _run(w, 3)
    assert (w.hp[u] == w.ks[sim.ARCHER, sim.HP]).all() and w.y[m] < Y
    assert w.b_hp[p].min() < BUILDINGS[WALL].hp
    w.x[m], w.y[m] = 1360, Y + 26                                    # entré : il monte par l'intérieur
    _run(w, 2)
    assert w.hp[u].min() < w.ks[sim.ARCHER, sim.HP]


def _brutes(w, spots, kind=sim.TROLL):
    """Monstres redoutables plantés là : ils frappent, mais ne marchent pas."""
    w.ks[kind, sim.SPEED] = 0.0
    w.ks[kind, sim.DPS] = 500.0
    return [_monster(w, x, y, kind) for x, y in spots]


@pytest.mark.parametrize("kind", [sim.ORC, sim.TROLL, sim.WARLORD, sim.COLOSSUS])
def test_no_melee_reaches_the_men_on_a_wall_from_below(world, kind):
    """Devant, au bout du mur, coup de zone compris : personne en haut n'est touché, ni au pied, derrière."""
    w = world
    p = _wall(w)
    w.b_hp[p] = 1e9
    r = _regs(w, sim.ARCHER)[0]
    w.reg_files[r] = w.reg_tfiles[r] = 10
    u = _put(w, r, 1360, Y - rmp.FRONT)
    w.x[u[:3]], w.y[u[:3]] = [1190, 1190, 1534], [Y - 5, Y + 5, Y]             # aux deux bouts
    w.ks[sim.ARCHER, sim.DPS] = w.ks[sim.ARCHER, sim.SPEED] = 0.0
    assert (w.y[u] > Y + 18).any()                                            # un dernier rang au pied du mur
    _brutes(w, [(1360, Y - 28), (1300, Y - 30), (1172, Y), (1552, Y)], kind)
    _run(w, 2)
    assert (w.hp[u] == w.ks[sim.ARCHER, sim.HP]).all()


def test_a_taunted_monster_does_not_reach_the_hero_on_a_wall():
    w = sim.World(sim.Settings(monsters=0))
    w.claim_commander("joueur")
    p = _wall(w)
    w.b_hp[p] = 1e9
    h = w.hero_unit(0)
    r = int(w.reg[h])
    _put(w, r, 1360, Y)
    m = _brutes(w, [(1360, Y - 28)], sim.ORC)[0]
    w.taunt_units(0, np.array([m]), 5.0)
    hp = w.hp[h]
    _run(w, 2)
    assert w.hp[h] >= hp


@pytest.mark.parametrize("dx,dy,ang", [(0, 0, 90), (0, 0, -90), (24, 10, 90), (20, 0, 0), (16, 16, 45), (0, 30, -60),
                                       (-10, 5, 130)])
def test_neighbouring_walls_are_welded(world, dx, dy, ang):
    """Deux murs qui se touchent presque, à tout angle : leurs faces n'en font qu'une, sans passage."""
    w = world
    a = _wall(w, 1200.0, 8)
    ang = math.radians(ang)
    x0, y0 = 1440.0 + dx + 16 * math.cos(ang), Y + dy + 16 * math.sin(ang)
    b = _wall(w, x0, 8, y0, ang=ang)
    ramp = w.ramparts
    assert any({j[0], j[1]} == {a[-1], b[0]} for j in ramp.joints()) or (dx, dy, ang) == (0, 0, 0)
    g = ramp.grid.reshape(w.ocols + 2 * rmp.PAD, w.orows + 2 * rmp.PAD)
    face = g == rmp.FACE
    i, j = (int(v // 4) + rmp.PAD for v in (1300.0, Y - 19))
    seen, todo = {(i, j)}, [(i, j)]                               # les deux faces ne font qu'une, d'un seul tenant
    while todo:
        i, j = todo.pop()
        for q in ((i + s, j + t) for s in (-1, 0, 1) for t in (-1, 0, 1)):
            if q not in seen and face[q]:
                seen.add(q)
                todo.append(q)
    far = (1440.0 + dx + 100 * math.cos(ang) + 19 * math.sin(ang), Y + dy + 100 * math.sin(ang) - 19 * math.cos(ang))
    assert (int(far[0] // 4) + rmp.PAD, int(far[1] // 4) + rmp.PAD) in seen


def _ring(w):
    """Un mur rectiligne percé d'une porte au milieu, prolongé jusqu'aux bords de la carte."""
    n = int(w.w // 32)
    p = [b for b in _wall(w, 16.0, n) if b >= 0]
    mid = int(np.argmin(np.abs(w.b_x[p] - 1360)))
    trio = np.array(p[mid - 1:mid + 2])
    w.b_type[trio] = GATE
    w.b_hp[trio] = BUILDINGS[GATE].hp
    w.ramparts.gate[trio] = trio[0]
    w.b_version += 1
    return p, int(trio[1])


def test_a_closed_gate_stops_the_regiment_an_open_one_lets_it_through(world):
    w = world
    _, g = _ring(w)
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, 1360, Y + 150)
    w.ramparts.refresh()
    w.order_line(0, [r], 1360, Y - 200, 1360, Y - 200)
    assert w.reg_shut[r]
    _run(w, 8)
    assert (w.y[u] > Y).all()
    assert w.ramparts.order(0, g, "open")
    assert _run(w, 40, lambda: (w.y[u] < Y - 40).all()), (w.y[u].max(), w.reg_cy[r])
    assert w.ramparts.order(0, g, "close")
    w.order_line(0, [r], 1360, Y + 200, 1360, Y + 200)
    _run(w, 8)
    assert (w.y[u] < Y).all()                                        # et on ne rentre plus


@pytest.mark.parametrize("start", [(1450, 300), (1500, 420), (1250, 420)])
def test_a_garrison_coming_from_outside_leaves_nobody_behind(world, start):
    """Entrés par la porte voisine : personne ne reste collé à la face du mur, et la porte peut se refermer."""
    w = world
    p = _wall(w)
    w.ramparts.order(0, p[8], "gate")
    _run(w, rmp.GATE_TIME + 0.2)
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, *start)
    w.order_line(0, [r], 1300, Y + 3, 1300, Y + 3)
    assert _run(w, 25, lambda: not w.reg_moving[r] and (w.y[u] > Y - rmp.TOP_OUT - 2).all()), w.y[u].min()
    _run(w, 2)
    assert w.ramparts.order(0, p[8], "close")


@pytest.mark.parametrize("ang", [0.0, 0.63, 1.2])
@pytest.mark.parametrize("shut", [True, False])
def test_stragglers_outside_walk_along_the_wall_to_an_opening(world, ang, shut):
    """Huit soldats laissés contre la face du mur le longent jusqu'à la porte ouverte ou jusqu'au bout."""
    w = world
    p = _wall(w, 1100.0, 11, ang=ang)
    trio = p[7:10]
    w.b_type[trio] = GATE
    w.ramparts.gate[trio] = trio[0]
    w.ramparts.open[trio] = not shut
    w.b_version += 1
    w.ramparts.refresh()
    ux, uy, nx, ny = (float(v) for v in w.ramparts._axes(p[4]))
    x, y = float(w.b_x[p[4]]), float(w.b_y[p[4]])
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, x, y, math.atan2(ny, nx))
    q = u[:8]
    along = np.linspace(-150, 240, 8)
    w.x[q], w.y[q] = x + ux * along + nx * 27, y + uy * along + ny * 27
    assert _run(w, 12, lambda: ((w.x[q] - x) * nx + (w.y[q] - y) * ny < 16).all())


def test_no_gate_closes_on_someone(world):
    w = world
    _, g = _ring(w)
    w.ramparts.order(0, g, "open")
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, 1360, Y + 300)
    w.x[u[0]], w.y[u[0]] = 1390, Y - 10
    assert w.ramparts.state(g)[0] == 3 and not w.ramparts.order(0, g, "close")
    w.x[u[0]], w.y[u[0]] = 1390, Y + 60
    m = _monster(w, 1340, Y)
    assert not w.ramparts.order(0, g, "close")
    w.alive[m] = False
    assert w.ramparts.order(0, g, "close") and w.ramparts.state(g)[0] == 1


def test_the_horde_streams_through_an_open_gate_and_breaks_a_closed_one(world):
    w = world
    p, g = _ring(w)
    w.ramparts.order(0, g, "open")
    m = _monster(w, 1360, Y - 100)
    assert _run(w, 8, lambda: w.y[m] > Y + 40)
    assert w.b_hp[p].min() == BUILDINGS[GATE].hp       # (elle ne s'est pas arrêtée dessus)
    w.alive[m] = False
    w.ramparts.order(0, g, "close")
    m = _monster(w, 1360, Y - 60)
    _run(w, 4)
    trio = w.ramparts.pieces(g)
    assert w.y[m] < Y and len(set(np.round(w.b_hp[trio], 6))) == 1 and w.b_hp[g] < BUILDINGS[GATE].hp
    w.b_hp[trio] = 0.5
    _run(w, 1)
    assert (w.b_type[trio] == -1).all() and (w.ramparts.gate == -1).all()     # elle tombe d'un coup


def test_ai_regiments_and_routed_soldiers_are_never_locked_out(world):
    w = world
    _ring(w)
    w.humans.clear()
    r = _regs(w, sim.ARCHER)[0]
    u = _put(w, r, 1360, Y - 150)
    w.ramparts.refresh()
    w._send(r, 1360.0, Y + 150, math.pi / 2, 10)
    w.home_x[r], w.home_y[r] = 1360.0, Y + 150
    assert w.reg_climb[r] and not w.reg_shut[r]
    assert _run(w, 20, lambda: (w.y[u] > Y).all())
    w.humans[0] = "joueur"
    _put(w, r, 1360, Y - 150)
    w.reg_morale[r] = -50.0
    assert _run(w, 20, lambda: (w.y[u] > Y).all())


def test_flip_changes_the_climbing_side_unless_manned(world):
    w = world
    p = _wall(w)
    r = _regs(w, sim.ARCHER)[0]
    _put(w, r, 1360, Y)
    assert not w.ramparts.order(0, p[0], "flip")
    _put(w, r, 1360, Y + 300)
    assert w.ramparts.order(0, p[0], "flip")
    assert np.allclose(np.cos(w.b_ang[p]), -1.0)


def test_diagonal_wall_seals_and_its_gate_lets_through(world):
    """Un mur en biais n'a pas de fuite dans la grille de marche, et sa porte y ouvre bien un passage."""
    w = world
    p = _wall(w, 900.0, 24, 300.0, ang=math.pi / 5)
    ramp = w.ramparts
    a, b = (900.0 + 420, 300.0 + 120), (900.0 + 180, 300.0 + 330)
    assert ramp.crossed(*a, *b)
    assert w._find_walk(*a, *b)                                     # il fait le tour
    trio = np.array(p[11:14])
    w.b_type[trio] = GATE
    ramp.gate[trio] = trio[0]
    w.b_version += 1
    ramp.refresh()
    long = w._find_walk(*a, *b)
    ramp.order(0, int(trio[1]), "open")
    ramp.refresh()
    short = w._find_walk(*a, *b)

    def size(path):
        pts = [a, *path, b]
        return sum(math.dist(u, v) for u, v in zip(pts[:-1], pts[1:], strict=True))
    assert size(short) < 0.7 * size(long)


def test_raze_and_message(world):
    w = world
    p, g = _ring(w)
    assert w.ramparts.order(0, g, "raze") and (w.b_type[p] == -1).sum() == 3
    assert not w.ramparts.order(1, p[0], "raze")
    m = client_msg.validate_python({"t": "wall", "b": 3, "do": "raise", "one": True})
    assert m.do == "raise" and m.one
