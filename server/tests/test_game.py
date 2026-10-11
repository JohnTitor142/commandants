"""Règles du jeu (sans réseau)."""
import math

import pytest

from app.game import (
    BUILD_RADIUS,
    BUILDINGS,
    INCOME,
    QUEUE_MAX,
    START_GOLD,
    TICK_RATE,
    UNIT_CAP,
    UNITS,
    Settings,
    World,
    formation_offsets,
    rect_poly_overlap,
)

DT = 1.0 / TICK_RATE


def duel(**kw) -> tuple[World, int, int]:
    """Partie à deux humains (Bleu contre Rouge), sans IA."""
    w = World(Settings(fill_to=0, **kw), seed=1)
    a = w.add_player("Bleu").id
    b = w.add_player("Rouge").id
    assert w.phase == "play"
    return w, a, b


def run(w: World, seconds: float) -> None:
    for _ in range(int(seconds * TICK_RATE)):
        w.step(DT)


def spawn(w: World, cid: int, kind: str, x: float, y: float):
    return w._add_unit(w.commanders[cid], kind, x, y)


def hq_spot(w: World, team: int, dx: float = 0, dy: float = -250) -> tuple[float, float]:
    hq = w.hq(team)
    return (hq.x + (dx if team == 0 else -dx), hq.y + dy)


# ------------------------------------------------------------------ équipes
def test_teams_are_balanced_and_ai_fills_to_three_vs_three():
    w = World(Settings(fill_to=6), seed=1)
    a = w.add_player("Alice")
    assert a.team == 0 and w.phase == "play"
    assert len(w.team_of(0)) == 3 and len(w.team_of(1)) == 3
    assert sum(1 for c in w.commanders.values() if c.human) == 1
    b = w.add_player("Bob")
    assert b.team == 1                          # l'équipe qui a le moins d'humains
    assert len(w.commanders) == 6               # Bob a pris la place d'une IA


def test_human_takes_over_an_ai_army_and_ai_takes_it_back_on_leave():
    w = World(Settings(fill_to=6), seed=1)
    w.add_player("Alice")
    ai = next(c for c in w.team_of(1) if not c.human)
    u = spawn(w, ai.id, "infantry", 3000, 1400)
    bob = w.add_player("Bob")
    assert bob.id == ai.id and bob.human and w.units[u.id].owner == bob.id
    w.remove_player(bob.id)
    assert not w.commanders[bob.id].human and u.id in w.units     # une IA reprend l'armée


def test_full_game_refuses_a_seventh_human_and_empty_server_resets():
    w = World(Settings(fill_to=6), seed=1)
    ids = [w.add_player(f"J{i}").id for i in range(6)]
    assert all(c.human for c in w.commanders.values())
    assert w.add_player("en trop") is None
    for cid in ids:
        w.remove_player(cid)
    assert w.commanders == {} and w.phase == "wait"


def test_without_ai_a_lone_player_waits_for_an_opponent():
    w = World(Settings(fill_to=0), seed=1)
    a = w.add_player("Seul")
    assert w.phase == "wait"
    gold = w.commanders[a.id].gold
    run(w, 2)
    assert w.commanders[a.id].gold == gold      # rien ne bouge en attente
    w.add_player("Adversaire")
    assert w.phase == "play"


# ------------------------------------------------------------------ économie
def test_gold_income_over_time():
    w, a, _ = duel()
    assert w.commanders[a].gold < START_GOLD + 10
    run(w, 10)
    assert w.commanders[a].gold == pytest.approx(START_GOLD + 10 * INCOME, rel=0.05)


def test_income_ramps_up_during_the_game():
    w, _, _ = duel()
    first = w.income()
    w.now += 600
    assert w.income() > first * 1.5


# ------------------------------------------------------------------ construction
def test_build_costs_gold_and_takes_time():
    w, a, _ = duel()
    x, y = hq_spot(w, 0)
    b = w.build(a, "barracks", x, y)
    assert b is not None and not b.done
    assert w.commanders[a].gold == START_GOLD - BUILDINGS["barracks"].cost
    assert b.hp < BUILDINGS["barracks"].hp
    run(w, BUILDINGS["barracks"].build_time + 0.2)
    assert b.done and b.hp == pytest.approx(BUILDINGS["barracks"].hp)


def test_build_refused_without_enough_gold():
    w, a, _ = duel()
    w.commanders[a].gold = 10
    assert w.build(a, "barracks", *hq_spot(w, 0)) is None and w.last_error == "or insuffisant"


@pytest.mark.parametrize("where,reason", [
    ("far", "trop loin de votre camp"),
    ("on_hq", "trop près d'un bâtiment"),
    ("off_map", "hors carte"),
    ("forest", "obstacle"),
])
def test_invalid_placements_are_refused(where, reason):
    w, a, _ = duel()
    hq = w.hq(0)
    forest = next(bl for bl in w.map.blockers if bl.contains(1100, 880))     # forêt entre couloirs haut et milieu
    fx = sum(p[0] for p in forest.poly) / len(forest.poly)
    fy = sum(p[1] for p in forest.poly) / len(forest.poly)
    spots = {"far": (2400, 1400), "on_hq": (hq.x + 60, hq.y), "off_map": (10, hq.y), "forest": (fx, fy)}
    if where == "forest":                        # la forêt doit être à portée de construction pour tester l'obstacle
        w._add_building(0, None, "tower", fx - 330, fy, done=True)
    w.commanders[a].gold = 10_000
    assert w.build(a, "barracks", *spots[where]) is None
    assert w.last_error == reason
    assert w.commanders[a].gold == 10_000      # rien n'est débité


def test_cannot_build_near_the_enemy_base():
    w, a, _ = duel()
    w.commanders[a].gold = 10_000
    assert w.build(a, "tower", *hq_spot(w, 1)) is None


def test_build_radius_grows_with_finished_buildings():
    w, a, _ = duel()
    w.commanders[a].gold = 10_000
    hq = w.hq(0)
    far = (hq.x + BUILD_RADIUS + 300, hq.y)
    assert w.placement_error(0, "tower", *far) == "trop loin de votre camp"
    t = w.build(a, "tower", hq.x + 450, hq.y)
    assert t is not None
    assert w.placement_error(0, "tower", *far) == "trop loin de votre camp"   # pas encore terminée
    run(w, BUILDINGS["tower"].build_time + 0.2)
    assert w.placement_error(0, "tower", *far) is None


# ------------------------------------------------------------------ production
def finished(w: World, cid: int, kind: str, dy: float = -250):
    w.commanders[cid].gold = 10_000
    team = w.commanders[cid].team
    b = w.build(cid, kind, *hq_spot(w, team, dy=dy))
    assert b is not None, w.last_error
    b.built, b.hp = 1.0, BUILDINGS[kind].hp
    return b


def test_training_produces_a_unit_after_its_time():
    w, a, _ = duel()
    b = finished(w, a, "barracks")
    gold = w.commanders[a].gold
    assert w.train(a, b.id, "infantry")
    assert w.commanders[a].gold == gold - UNITS["infantry"].cost
    run(w, UNITS["infantry"].train - 0.5)
    assert w.unit_count(a) == 0
    run(w, 0.7)
    assert w.unit_count(a) == 1


def test_training_rules_ownership_kind_queue_and_construction():
    w, a, b_ = duel()
    b = finished(w, a, "barracks")
    assert not w.train(b_, b.id, "infantry")     # pas son bâtiment
    assert not w.train(a, b.id, "archer")        # une caserne ne forme pas d'archers
    for _ in range(QUEUE_MAX):
        assert w.train(a, b.id, "infantry")
    assert not w.train(a, b.id, "infantry")      # file pleine
    w.commanders[a].gold = 10_000
    site = w.build(a, "archery", *hq_spot(w, 0, dy=250))
    assert site is not None and not site.done
    assert w.train(a, site.id, "archer")         # on peut commander pendant le chantier...
    run(w, 3)
    assert w.unit_count(a) == 0 or all(u.kind == "infantry" for u in w.units.values())   # ... rien ne sort


def test_unit_cap_counts_alive_and_queued_units():
    w, a, _ = duel()
    b = finished(w, a, "barracks")
    for i in range(UNIT_CAP - 2):
        spawn(w, a, "infantry", 200 + (i % 5) * 30, 1100 + (i // 5) * 30)
    assert w.train(a, b.id, "infantry") and w.train(a, b.id, "infantry")
    assert not w.train(a, b.id, "infantry")      # 38 en vie + 2 en file = plafond


def test_rally_point_sends_new_units_there():
    w, a, _ = duel()
    b = finished(w, a, "barracks")
    rally = (b.x + 400, b.y)
    assert w.set_rally(a, b.id, *rally)
    w.train(a, b.id, "infantry")
    run(w, UNITS["infantry"].train + 8)
    u = next(iter(w.units.values()))
    assert math.dist(u.pos, rally) < 40


# ------------------------------------------------------------------ déplacement
def test_group_move_reaches_destination_dispersed():
    w, a, _ = duel()
    units = [spawn(w, a, "infantry", 900 + (i % 4) * 32, 1300 + (i // 4) * 32) for i in range(12)]
    goal = (1800, 1400)
    assert w.order_move(a, [u.id for u in units], *goal) == 12
    run(w, 20)
    assert all(u.mode == "idle" for u in units)
    assert all(math.dist(u.pos, goal) < 140 for u in units)
    pts = [u.pos for u in units]
    assert min(math.dist(p, q) for i, p in enumerate(pts) for q in pts[i + 1:]) > 20   # pas empilées


def test_group_shares_one_distance_map():
    w, a, _ = duel()
    units = [spawn(w, a, "archer", 700 + i * 25, 1400) for i in range(10)]
    before = w.fields.computed
    w.order_move(a, [u.id for u in units], 2400, 400)      # couloir du haut : il faut contourner la forêt
    run(w, 3)
    assert w.fields.computed - before <= 2


def test_units_go_around_the_forest():
    w, a, _ = duel()
    u = spawn(w, a, "cavalry", 1000, 1400)
    w.order_move(a, [u.id], 1050, 320)                     # de l'autre côté de la forêt du nord
    run(w, 25)
    assert math.dist(u.pos, (1050, 320)) < 30


def test_cannot_order_someone_elses_units():
    w, a, b = duel()
    u = spawn(w, b, "infantry", 3000, 1400)
    assert w.order_move(a, [u.id], 100, 100) == 0 and u.mode == "idle"


def test_formation_offsets_are_distinct_and_closest_first():
    pts = formation_offsets(20, 30)
    assert len(set(pts)) == 20 and pts[0] == (0.0, 0.0)
    assert all(math.hypot(*pts[i]) <= math.hypot(*pts[i + 1]) for i in range(19))


# ------------------------------------------------------------------ combat
def test_idle_units_fight_the_closest_enemy_and_one_dies():
    w, a, b = duel()
    x = spawn(w, a, "infantry", 2300, 1250)
    y = spawn(w, b, "archer", 2420, 1250)
    run(w, 25)
    assert (x.id in w.units) != (y.id in w.units)          # l'un des deux est mort


def test_no_friendly_fire():
    w, a, _ = duel()
    x = spawn(w, a, "infantry", 2300, 1250)
    y = spawn(w, a, "archer", 2340, 1250)
    assert w.order_attack(a, [x.id], y.id) == 0
    run(w, 5)
    assert x.hp == UNITS["infantry"].hp and y.hp == UNITS["archer"].hp


def test_attack_order_kills_a_building():
    w, a, b = duel()
    target = finished(w, b, "tower")
    units = [spawn(w, a, "infantry", target.x - 600 + i * 30, target.y - 100) for i in range(12)]
    assert w.order_attack(a, [u.id for u in units], target.id) == 12
    for _ in range(30):
        run(w, 1)
        if target.id not in w.buildings:
            break
    assert target.id not in w.buildings
    assert any(ev[0] == "boom" for ev in w.events)


def test_tower_shoots_enemy_units_and_emits_shot_trails():
    w, a, b = duel()
    t = finished(w, a, "tower")
    e = spawn(w, b, "archer", t.x + 150, t.y)
    w.order_stop(b, [e.id])
    run(w, 0.5)
    assert e.hp < UNITS["archer"].hp and w.shots


def test_archer_shoots_from_range():
    w, a, b = duel()
    arc = spawn(w, a, "archer", 2200, 1250)
    tgt = spawn(w, b, "infantry", 2370, 1250)
    w.order_attack(a, [arc.id], tgt.id)
    run(w, 1.5)
    assert tgt.hp < UNITS["infantry"].hp
    assert math.dist(arc.pos, (2200, 1250)) < 5            # déjà à portée : il ne bouge pas


def test_attack_move_engages_on_the_way():
    w, a, b = duel()
    u = spawn(w, a, "cavalry", 1600, 1250)
    e = spawn(w, b, "archer", 2300, 1250)
    w.order_stop(b, [e.id])
    w.order_move(a, [u.id], 3200, 1250, attack=True)
    run(w, 15)
    assert e.id not in w.units


# ------------------------------------------------------------------ victoire
def test_destroying_the_hq_wins_and_a_new_game_starts():
    w, a, _ = duel(end_seconds=2)
    hq = w.hq(1)
    hq.hp = 1
    u = spawn(w, a, "infantry", hq.x - hq.half - 20, hq.y)
    w.order_attack(a, [u.id], hq.id)
    run(w, 1)
    assert w.phase == "end" and w.winner == 0
    game = w.game_no
    run(w, 1.5)
    assert w.phase == "play" and w.game_no == game + 1
    assert w.hq(1).hp == BUILDINGS["hq"].hp and not w.units
    assert w.commanders[a].gold < START_GOLD + 10


def test_ai_versus_ai_ends_with_a_victory():
    w = World(Settings(fill_to=6), seed=7)
    w.start_ai_match()
    for _ in range(int(20 * 60 * TICK_RATE)):
        w.step(DT)
        if w.tick % 2 == 0:
            w.snapshot()
        if w.phase == "end":
            break
    assert w.winner in (0, 1)
    assert w.now - w.started_at < 20 * 60


# ------------------------------------------------------------------ carte et géométrie
def test_map_bases_are_mutually_reachable_and_lanes_free():
    w = World(Settings(fill_to=0), seed=1)
    nav = w.nav
    hq0, hq1 = w.hq(0), w.hq(1)
    field = nav.distance_field(nav.border_cells(*hq1.rect))
    assert all(field[c] < 2**31 - 1 for c in nav.border_cells(*hq0.rect)[:5])
    for team in (0, 1):
        for name, pts in w.lanes[team].items():
            for x, y in pts:
                assert not nav.is_blocked(nav.cell_of(x, y)), (team, name, x, y)


def test_map_is_symmetric():
    w = World(Settings(fill_to=0), seed=1)
    assert w.map.hq[1] == (w.map.w - w.map.hq[0][0], w.map.hq[0][1])
    assert (w.nav.static == w.nav.static[::-1, :]).mean() > 0.99


def test_rect_poly_overlap():
    tri = ((0, 0), (100, 0), (0, 100))
    assert rect_poly_overlap(10, 10, 20, 20, tri)
    assert not rect_poly_overlap(60, 60, 90, 90, tri)       # dans la boîte englobante, mais hors du triangle
    assert not rect_poly_overlap(200, 0, 300, 50, tri)


# ------------------------------------------------------------------ snapshots
def decode(state: dict, snap: dict) -> None:
    """Applique un snapshot comme le client (net.js)."""
    if "full" in snap:
        state.clear()
        state.update({r[0]: [r[3], r[4]] for r in snap["full"]["u"]})
    for r in snap.get("nu", []):
        state[r[0]] = [r[3], r[4]]
    u, prev = snap.get("u", []), 0
    for i in range(0, len(u), 3):
        prev += u[i]
        state[prev][0] += u[i + 1]
        state[prev][1] += u[i + 2]
    for i in snap.get("du", []):
        state.pop(i, None)


def test_snapshot_deltas_rebuild_the_exact_positions():
    w, a, b = duel()
    for i in range(8):
        spawn(w, a if i % 2 else b, "infantry", 1800 + i * 60, 1300 + (i % 3) * 50)
    state: dict = {}
    decode(state, w.snapshot())
    ids = list(w.units)
    w.order_move(a, ids, 2400, 1400)
    w.order_move(b, ids, 2400, 1400)
    for k in range(200):
        w.step(DT)
        if k % 2:
            decode(state, w.snapshot())
    for u in w.units.values():
        assert state[u.id] == [round(u.pos[0]), round(u.pos[1])]
    assert set(state) == set(w.units)


def test_snapshot_only_sends_what_changed_and_resyncs_periodically():
    w, a, _ = duel()
    spawn(w, a, "infantry", 1000, 1400)
    first = w.snapshot()
    assert "full" in first and len(first["full"]["u"]) == 1
    w.step(DT)
    quiet = w.snapshot()
    assert "u" not in quiet and "full" not in quiet and "nu" not in quiet
    run(w, 5.1)
    assert "full" in w.snapshot()


def test_me_reports_gold_queue_and_rally():
    w, a, _ = duel()
    b = finished(w, a, "barracks")
    w.train(a, b.id, "infantry")
    w.set_rally(a, b.id, 800, 900)
    me = w.me(a)
    assert me["cap"] == UNIT_CAP and me["n"] == 0
    assert me["q"] == [[b.id, 0, ["infantry"], 800, 900]]
