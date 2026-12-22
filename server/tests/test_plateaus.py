"""Plateaux (terrain en hauteur) : format des cartes, falaises infranchissables sauf par les rampes, avantage des
tireurs postés en haut, et poursuite : la horde fait le tour pour aller chercher ceux qui lui tirent dessus."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.content.maps import CLIFF, available, load, parse, path_warnings, plateau_warnings, reachable
from app.content.units import UNITS
from app.sim import CELL, HIGH_COVER, HIGH_REACH, REG_LINE, TICK_RATE, Settings, World, map_preview

ID = {u.id: i for i, u in enumerate(UNITS)}
DT = 1 / TICK_RATE
# QG à l'ouest ; un plateau de 640 x 512 dont la seule rampe est à l'EST ; la horde arrive du nord-est
PLAT = {"rect": [2560, 1280, 640, 512], "ramps": [{"side": "e", "at": 192, "width": 192}]}
SPEC = {"base": [800, 1600], "spawns": [[4500, 300, 30, 30]], "sectors": {"facing": 180, "arc": 120},
        "plateaus": [PLAT]}
PATHS = {"paths": [{"points": [[4500, 300], [4300, 1000], [1900, 1000]], "width": 160}]}
TOP = (2880.0, 1536.0)


def _world(monkeypatch, spec=SPEC, clear=True, **kw) -> World:
    m = parse("essai", spec)
    monkeypatch.setattr(sim, "load_map", lambda _id: m)
    w = World(Settings(**{"map": "essai", "waves": 0, "monsters": 0, **kw}))
    if clear:                                              # terrain vide : le test pose ce dont il a besoin
        w.alive[:] = False
        w.reg_state[:] = sim.REG_EMPTY
        w.reg_hero[:] = False
        w.vacant = [[] for _ in range(4)]
        w._update_ai = lambda: None
        w._update_heroes = lambda dt: None
    return w


def _regiment(w: World, r: int, kind: str, x: float, y: float, face: float = 0.0) -> np.ndarray:
    k = ID[kind]
    w.reg_state[r], w.reg_owner[r], w.reg_kind[r], w.reg_cap[r] = REG_LINE, 0, k, sim.KIND_SIZE[k]
    w.reg_form[r], w.reg_speed[r] = sim.KIND_FORM[k], w.ks[k, sim.SPEED]
    w.reg_cx[r], w.reg_cy[r], w.reg_face[r] = x, y, face
    w.reg_tx[r], w.reg_ty[r], w.reg_tface[r] = x, y, face
    w.reg_alive[r] = w.reg_cap[r]
    ids = []
    for s in range(int(w.reg_cap[r])):
        px, py = w._slot_pos(r, s)
        ids.append(w._spawn(0, k, px, py, reg=r, slot=s))
    return np.array(ids)


def _monster(w: World, kind: str, x: float, y: float, seg: int = -1) -> int:
    i = w._spawn(1, ID[kind], x, y)
    w.m_seg[i] = seg
    return i


def _cell(grid, x, y):
    return grid[(np.asarray(x) // CELL).astype(int), (np.asarray(y) // CELL).astype(int)]


# ------------------------------------------------------------------ cartes
def test_plateaus_are_parsed_into_cliffs_and_ramps():
    m = parse("t", SPEC)
    p = m.plateaus[0]
    assert p.ramp_rects() == [(3136, 1472, 64, 192)]
    area = sum(w * h for _, _, w, h in p.cliffs()) - 4 * CLIFF * CLIFF      # les 4 coins sont comptés deux fois
    assert area == 640 * 512 - (640 - 2 * CLIFF) * (512 - 2 * CLIFF) - 64 * 192
    assert parse("t", {k: v for k, v in SPEC.items() if k != "plateaus"}).plateaus == ()
    assert plateau_warnings(m) == []


@pytest.mark.parametrize(("change", "words"), [
    ({"rect": [2570, 1280, 640, 512]}, "multiples de 64"), ({"rect": [2560, 1280, 256, 512]}, "au moins"),
    ({"rect": [4480, 1280, 640, 512]}, "hors du terrain"), ({"rect": [832, 1280, 640, 512]}, "QG"),
    ({"rect": [4288, 128, 512, 512]}, "arrivée"), ({"ramps": []}, "rampes"),
    ({"ramps": [{"side": "e", "at": 0, "width": 192}]}, "rampe e"),
    ({"ramps": [{"side": "e", "at": 192, "width": 128}]}, "rampe e"),
    ({"ramps": [{"side": "x", "at": 192, "width": 192}]}, "attendu"), ({"rect": "x"}, "attendu"),
])
def test_bad_plateaus_are_refused(change, words):
    with pytest.raises(ValueError, match=words):
        parse("t", {**SPEC, "plateaus": [{**PLAT, **change}]})


def test_plateaus_cannot_overlap_and_a_blocked_ramp_is_reported():
    with pytest.raises(ValueError, match="autre plateau"):
        parse("t", {**SPEC, "plateaus": [PLAT, {**PLAT, "rect": [3136, 1280, 640, 512]}]})
    with pytest.raises(ValueError, match="obstacle"):
        parse("t", {**SPEC, "obstacles": [[2600, 1300, 40, 40]]})
    shut = parse("t", {**SPEC, "obstacles": [[3200, 1280, 100, 512]]})
    assert any("aucune rampe" in x for x in map_preview(shut)["warnings"])


def test_every_map_of_the_game_with_plateaus_is_sound():
    assert load("grand-carrefour").plateaus
    for i in available():
        m = load(i)
        assert plateau_warnings(m) == [], i
        if m.plateaus:
            assert all(reachable(m)) and path_warnings(m) == [] and map_preview(m)["warnings"] == [], i


# ------------------------------------------------------------------ déplacements
def test_a_wide_regiment_climbs_by_the_ramp_and_comes_down_again(monkeypatch):
    w = _world(monkeypatch)
    ids = _regiment(w, 0, "archer", 2300, 1536)
    crossed = np.zeros(len(ids), dtype=bool)
    for goal, high in ((TOP, True), ((2300.0, 1536.0), False)):   # montée (rampe de l'autre côté), puis descente
        w.order_line(0, [0], *goal, *goal)
        for _ in range(int(75 * TICK_RATE)):
            w.step(DT)
            assert not _cell(w.cliff, w.x[ids], w.y[ids]).any()
            crossed |= _cell(w.ramp, w.x[ids], w.y[ids])
        assert not w.reg_moving[0]
        assert (w._on_high(w.x[ids], w.y[ids]) == high).all()
        assert np.hypot(w.x[ids] - goal[0], w.y[ids] - goal[1]).max() < 150
    assert crossed.all()


def test_a_regiment_at_the_edge_stays_on_its_own_side(monkeypatch):
    w = _world(monkeypatch)
    up = _regiment(w, 0, "archer", 2660, 1536, math.pi)           # au bord ouest, face à l'ouest
    w.order_line(0, [0], 2660, 1700, 2660, 1360)                  # ligne plus longue que le bord n'est large
    for _ in range(10 * TICK_RATE):
        w.step(DT)
    assert w._on_high(w.x[up], w.y[up]).all()


def test_an_order_on_a_cliff_goes_to_the_edge_of_the_top(monkeypatch):
    w = _world(monkeypatch)
    _regiment(w, 0, "archer", 2300, 1536)
    w.order_line(0, [0], 2580, 1536, 2580, 1536)
    assert (w.reg_tx[0], w.reg_ty[0]) == (2640, 1536)             # au bord, en haut (jamais au pied)
    assert w.can_build(0, sim.TOWER, 2580, 1536) in ("sur une falaise", "trop loin du QG et de vos bâtiments")


# ------------------------------------------------------------------ combat
def test_melee_monsters_cannot_strike_through_a_cliff(monkeypatch):
    assert max(u.reach for u in UNITS if u.reach < 60) < CLIFF
    w = _world(monkeypatch)
    ids = _regiment(w, 0, "sword", 2650, 1536, math.pi)
    hp = w.hp[ids].sum()
    for y in range(1400, 1680, 20):
        _monster(w, "troll", 2555, y)
    for _ in range(2 * TICK_RATE):
        w.step(DT)
    assert w.hp[ids].sum() == hp


def test_shooters_on_a_plateau_reach_further(monkeypatch):
    reach = UNITS[ID["archer"]].reach
    for x, high in ((TOP[0], True), (1700.0, False)):
        w = _world(monkeypatch)
        ids = _regiment(w, 0, "archer", x, 1536)
        w.alive[ids[1:]] = False
        w.x[ids[0]], w.y[ids[0]] = x, 1536.0
        m = _monster(w, "orc", x, 1536 - reach * (1 + HIGH_REACH) / 2)     # entre les deux portées
        hp = w.hp[m]
        w.step(DT)
        assert (w.hp[m] < hp) == high


def test_shots_from_below_hurt_less(monkeypatch):
    lost = []
    for x in (2650.0, 1700.0):
        w = _world(monkeypatch)
        ids = _regiment(w, 0, "sword", x, 1536)
        w.alive[ids[1:]] = False
        w.x[ids[0]], w.y[ids[0]] = x, 1536.0
        _monster(w, "spitter", x - 130, 1536)                     # portée 160 : tire par-dessus la falaise
        hp = w.hp[ids[0]]
        w.step(DT)
        lost.append(hp - w.hp[ids[0]])
    assert lost[1] > 0 and lost[0] == pytest.approx(lost[1] * HIGH_COVER)


# ------------------------------------------------------------------ poursuite
@pytest.mark.parametrize("paths", [False, True])
def test_shot_monsters_go_around_to_reach_the_shooters(monkeypatch, paths):
    """Tireurs sur le plateau, rampe du côté opposé à la route : les monstres visés font le tour et montent."""
    w = _world(monkeypatch, {**SPEC, **(PATHS if paths else {})})
    ids = _regiment(w, 0, "archer", 2880, 1380, -math.pi / 2)
    w.u_taken[ids] = 0.0
    mons = np.array([_monster(w, "orc", 2780 + 20 * i, 1150, seg=1 if paths else -1) for i in range(8)])
    w.u_taken[mons] = 0.0                                         # personne ne meurt : on regarde les trajets
    ramped = np.zeros(8, dtype=bool)
    for _ in range(40 * TICK_RATE):
        w.step(DT)
        ramped |= _cell(w.ramp, w.x[mons], w.y[mons])
        assert not _cell(w.cliff, w.x[mons], w.y[mons]).any()
    assert ramped.all()
    assert (w.anim[mons] == sim.ANIM_ATTACK).any()                # au contact des archers


def test_monsters_walk_past_when_the_ramp_is_too_far(monkeypatch):
    monkeypatch.setattr(sim, "CHASE_R", 300.0)
    w = _world(monkeypatch, {**SPEC, **PATHS})
    ids = _regiment(w, 0, "archer", 2880, 1380, -math.pi / 2)
    w.u_taken[ids] = 0.0
    m = _monster(w, "orc", 2700, 1150, seg=1)
    w.u_taken[m] = 0.0
    for _ in range(15 * TICK_RATE):
        w.step(DT)
    assert w.x[m] < 2300                                          # il a suivi son chemin vers l'ouest


def test_a_monster_left_on_a_plateau_finds_its_way_down(monkeypatch):
    w = _world(monkeypatch, {**SPEC, **PATHS})
    m = _monster(w, "orc", *TOP, seg=1)                           # sa cible est morte, son chemin est caché
    w.u_taken[m] = 0.0
    for _ in range(60 * TICK_RATE):
        w.step(DT)
    assert not w._on_high(w.x[m:m + 1], w.y[m:m + 1])[0] and w.x[m] < 2560


def test_a_tower_on_a_plateau_is_hunted_too(monkeypatch):
    w = _world(monkeypatch)
    b = w._add_building(sim.TOWER, 0, 2880, 1450, done=True)
    hp = w.b_hp[b]
    for i in range(6):
        w.u_taken[_monster(w, "orc", 2780 + 25 * i, 1200)] = 0.0
    for _ in range(45 * TICK_RATE):
        w.step(DT)
    assert w.b_hp[b] < hp or w.b_type[b] < 0


def test_the_client_receives_the_plateaus(monkeypatch):
    w = _world(monkeypatch)
    assert w.static_info()["plateaus"] == [PLAT]


# ------------------------------------------------------------------ défauts trouvés à la relecture (22/12/2026)
def test_no_regiment_freezes_at_a_cliff_corner():
    """Ordres au hasard, du sol au plateau et retour, pour les 4 plateaus du Grand carrefour : le centre arrive toujours
    (avant : 1 ordre sur 3 restait figé au coin de la rampe)."""
    w = World(Settings(map="grand-carrefour", waves=0, monsters=0))
    w.alive[:] = False
    w.reg_state[:] = sim.REG_EMPTY
    _regiment(w, 0, "archer", 5300, 2200)
    rng = np.random.default_rng(5)
    late = []
    for trial in range(120):
        p = w.map.plateaus[trial % 4]
        up = (p.x + rng.uniform(5, p.w - 5), p.y + rng.uniform(5, p.h - 5))
        while True:
            down = (p.x + rng.uniform(-500, p.w + 500), p.y + rng.uniform(-500, p.h + 500))
            outside = not (p.x - 20 < down[0] < p.x + p.w + 20 and p.y - 20 < down[1] < p.y + p.h + 20)
            if outside and _cell(w.march_cost, *down):
                break
        a, b = (up, down) if trial % 2 else (down, up)
        w.reg_cx[0], w.reg_cy[0] = w._off_cliff(*a)
        w.reg_moving[0] = False
        w.order_line(0, [0], *b, *b)
        for _ in range(120 * TICK_RATE):
            w.tick += 1
            w._march(0, DT, {})
            assert not _cell(w.cliff, w.reg_cx[0], w.reg_cy[0])
            if not w.reg_moving[0]:
                break
        else:
            late.append((a, b))
    assert late == []


def test_soldiers_join_a_long_plateau_from_the_far_side(monkeypatch):
    long = {"rect": [1920, 1280, 1920, 512], "ramps": [{"side": "e", "at": 192, "width": 192}]}
    w = _world(monkeypatch, {**SPEC, "plateaus": [long]})
    ids = _regiment(w, 0, "archer", 2100, 1536, math.pi)
    late = ids[:10]
    w.x[late], w.y[late] = 1700, 1500 + 6 * np.arange(10)          # au pied de la falaise ouest ; rampe à l'est
    for _ in range(110 * TICK_RATE):
        w.step(DT)
    assert w._on_high(w.x[late], w.y[late]).all()


@pytest.mark.parametrize("n", range(4))
def test_monsters_climb_after_plateau_shooters_despite_the_army_at_the_base(n):
    """Grand carrefour, armée de départ en place : elle est souvent plus proche que les tireurs du plateau, mais ce sont
    eux que les monstres touchés vont chercher."""
    x, y, face, mx, my, seg = [(5104, 1440, math.pi, 4560, 1000, 1), (6560, 3560, -1.57, 6990, 3040, 3),
                               (4500, 4960, 0.0, 5230, 5400, 5), (2990, 2820, 1.57, 2600, 3400, 7)][n]
    w = World(Settings(map="grand-carrefour", waves=0, monsters=0))
    for o in range(4):
        w.claim_commander(f"p{o}")                              # des joueurs : l'IA ne déplace pas les régiments
    r = int(np.flatnonzero((w.reg_state == sim.REG_EMPTY) & ~w.reg_hero)[-1])
    ids = _regiment(w, r, "archer", x, y, face)
    w.u_taken[ids] = 0.0
    mons = np.array([_monster(w, "orc", mx + 30 * (i % 6) - 75, my + 30 * (i // 6), seg=seg) for i in range(24)])
    w.u_taken[mons] = 0.0
    w.m_lane[mons] = np.linspace(-0.45, 0.45, 24)                 # la horde occupe toute la largeur du chemin
    climbed = np.zeros(24, dtype=bool)
    shot = np.zeros(24, dtype=bool)
    for _ in range(60 * TICK_RATE):
        w.step(DT)
        climbed |= w._on_high(w.x[mons], w.y[mons])
        shot |= w.m_high[mons]
    assert shot.sum() >= 3 and climbed.sum() >= 0.6 * shot.sum(), (shot.sum(), climbed.sum())


@pytest.mark.parametrize("paths", [False, True])
def test_palisades_on_the_ramp_do_not_make_shooters_untouchable(monkeypatch, paths):
    w = _world(monkeypatch, {**SPEC, **(PATHS if paths else {})})
    ids = _regiment(w, 0, "archer", 2880, 1380, -math.pi / 2)
    w.u_taken[ids] = 0.0
    walls = [w._add_building(sim.PALISADE, 0, 3152 + 32 * c, 1488 + 32 * j, done=True)
             for c in range(2) for j in range(6)]
    w.b_ang[walls] = math.pi / 2
    w.b_version += 1
    hp = w.b_hp[walls].sum()
    mons = [_monster(w, "orc", 2700 + 20 * i, 1150, seg=1 if paths else -1) for i in range(12)]
    w.u_taken[mons] = 0.0
    for _ in range(60 * TICK_RATE):
        w.step(DT)
    assert w.b_hp[walls].sum() < hp                               # ils font le tour et attaquent le barrage


def test_a_start_place_outside_the_field_does_not_crash(monkeypatch):
    spec = {"size": [2400, 1600], "base": [1200, 800], "sectors": {"arc": 360}, "spawns": [[150, 800, 20, 60]],
            "plateaus": [{"rect": [1920, 1152, 320, 320], "ramps": [{"side": "n", "at": 64, "width": 192}]}]}
    w = _world(monkeypatch, spec, clear=False)
    for _ in range(40):
        w.step(DT)


def test_monsters_never_arrive_inside_a_cliff(monkeypatch):
    w = _world(monkeypatch, {**SPEC, "spawns": [[2880, 2304, 40, 250]]})
    for _ in range(20):
        w._spawn_monsters(100)
        m = np.flatnonzero(w.alive)
        assert not _cell(w.cliff, w.x[m], w.y[m]).any()
        w.alive[:] = False


def test_a_boss_killed_before_its_first_attack_does_not_crash(monkeypatch):
    w = _world(monkeypatch)
    w.phase = sim.PHASE_WAVE
    b = w._spawn(1, int(sim.IS_BOSS.argmax()), 4000, 600)
    w._update_bosses(DT)
    assert b in w.boss_cd
    w.alive[b] = False
    w._update_bosses(DT)
    assert b not in w.boss_cd


def test_chase_map_on_a_huge_window_uses_coarser_cells(monkeypatch):
    monkeypatch.setattr(sim, "CHASE_CELLS", 0)                    # force les cases de 64 px
    test_shot_monsters_go_around_to_reach_the_shooters(monkeypatch, True)
