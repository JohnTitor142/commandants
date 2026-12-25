"""Tests de la simulation de masse (étape 0) et du protocole binaire."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.content.units import GOLD_BY_KIND, KIND_SIZE
from app.sim import (
    BASE_X,
    BASE_Y,
    CAP,
    GOBLIN,
    HEADER,
    KIND_STATS,
    MIXED,
    MIXED_MORALE,
    REACH,
    REG_DTYPE,
    REG_EMPTY,
    REG_LINE,
    REG_REFORM,
    REG_ROUT,
    REG_SIZE,
    REG_TIME,
    SHOT_DTYPE,
    SNAP_DTYPE,
    SPEED,
    TICK_RATE,
    Settings,
    World,
)

DT = 1 / TICK_RATE


class Client:
    """Décodeur de référence, miroir de client/src/protocol.js : reconstruit l'état à partir des snapshots."""

    def __init__(self) -> None:
        self.alive = np.zeros(CAP, dtype=bool)
        self.x = np.zeros(CAP, dtype=np.int64)
        self.y = np.zeros(CAP, dtype=np.int64)
        self.kind = np.zeros(CAP, dtype=np.int64)
        self.flags = np.zeros(CAP, dtype=np.int64)
        self.shots: list[tuple[int, int, int]] = []      # tirs visibles reçus (tireur, x, y en px)

    def apply(self, buf: bytes) -> None:
        head = np.frombuffer(buf, HEADER, 1)[0]
        off = HEADER.itemsize + int(head["nreg"]) * REG_DTYPE.itemsize
        if head["type"] == 1:
            rec = np.frombuffer(buf, SNAP_DTYPE, int(head["count"]), off)
            off += rec.nbytes
            self.alive[:] = False
        else:
            mask = np.unpackbits(np.frombuffer(buf, np.uint8, CAP // 8, off)).astype(bool)
            off += CAP // 8
            rec = np.frombuffer(buf, SNAP_DTYPE, int(head["count"]), off)
            off += rec.nbytes
            is_new = np.zeros(CAP, dtype=bool)
            is_new[rec["id"]] = True                         # (sautées comprises : FLAG_JUMP, placées d'un coup)
            moved = np.flatnonzero(mask & self.alive & ~is_new)
            body = np.frombuffer(buf, np.uint8, len(moved) * 3, off).reshape(-1, 3)
            self.x[moved] += body[:, 0].view(np.int8)
            self.y[moved] += body[:, 1].view(np.int8)
            self.flags[moved] = body[:, 2]
            off += body.nbytes
            self.alive[:] = mask
        n = int(np.frombuffer(buf, "<u2", 1, off)[0])
        shots = np.frombuffer(buf, SHOT_DTYPE, n, off + 2)
        assert off + 2 + shots.nbytes == len(buf), "le bloc des tirs termine exactement le snapshot"
        self.shots += [(int(s["id"]), int(s["x"]), int(s["y"])) for s in shots]
        ids = rec["id"].astype(np.int64)
        self.alive[ids] = True
        self.x[ids], self.y[ids] = rec["x"], rec["y"]
        self.kind[ids], self.flags[ids] = rec["kind"], rec["flags"] & 0x7F
        self.jumped = ids[(rec["flags"] & 0x80) > 0] if head["type"] == 2 else ids[:0]


def test_a_unit_that_jumps_far_is_sent_whole_with_the_jump_flag():
    """Bond du héros : plus loin qu'un delta ne le permet (±127/8 px), l'unité est renvoyée en entier avec FLAG_JUMP
    (le client la place d'un coup) au lieu de glisser pendant des secondes ; une unité qui marche reste en delta."""
    w = World(Settings(monsters=0))
    c = Client()
    delta, key = w.snapshot(want_key=True)
    c.apply(key)
    i = int(np.flatnonzero(w.alive)[0])
    j = int(np.flatnonzero(w.alive)[1])
    w.x[i] += 300.0
    w.x[j] += 5.0
    c.apply(w.snapshot()[0])
    assert list(c.jumped) == [i]
    assert c.x[i] == round(w.x[i] * w.pos_scale) and c.flags[i] < 0x80
    assert c.x[j] == round(w.x[j] * w.pos_scale)
    c.apply(w.snapshot()[0])
    assert len(c.jumped) == 0


def test_world_runs_with_thousands_of_units():
    w = World(Settings(monsters=2000, waves=0))
    for _ in range(30 * TICK_RATE):
        w.step(DT)
    soldiers, monsters = w.counts()
    assert soldiers > 300
    assert monsters > 1000
    assert np.isfinite(w.x[w.alive]).all() and np.isfinite(w.y[w.alive]).all()


def test_monsters_flow_towards_the_base():
    w = World(Settings(monsters=300, waves=0))
    for _ in range(TICK_RATE):
        w.step(DT)
    m = w.alive & (w.team == 1)
    ids = np.flatnonzero(m)
    d0 = np.hypot(w.x[ids] - BASE_X, w.y[ids] - BASE_Y)
    for _ in range(5 * TICK_RATE):
        w.step(DT)
    still = ids[w.alive[ids]]
    d1 = np.hypot(w.x[still] - BASE_X, w.y[still] - BASE_Y)
    assert d1.mean() < d0[np.isin(ids, still)].mean() - 200


def test_monsters_never_stand_inside_obstacles():
    w = World(Settings(monsters=1500))
    for _ in range(20 * TICK_RATE):
        w.step(DT)
    ground = np.flatnonzero(w.alive & (w.team == 1) & (w.kind != 7))
    assert not w.blocked[(w.x[ground] // 32).astype(int), (w.y[ground] // 32).astype(int)].any()


def test_broken_regiment_routs_to_base_then_its_survivors_join_the_depot():
    """Moral à zéro : déroute vers le QG ; les rescapés rejoignent le dépôt de leur commandant et le régiment
    disparaît (plus de renforts gratuits : on rachète ou on reforme)."""
    w = World(Settings(monsters=0))
    w.claim_commander("joueur")                      # commandant 0 tenu par un joueur : l'IA ne reforme pas son dépôt
    r = 0
    owner, kind = int(w.reg_owner[r]), int(w.reg_kind[r])
    w.reg_morale[r] = -1.0
    w.step(DT)
    assert w.reg_state[r] == REG_ROUT
    for _ in range(40 * TICK_RATE):
        w.step(DT)
        if w.reg_state[r] == REG_EMPTY:
            break
    assert w.reg_state[r] == REG_EMPTY
    assert w.depot[owner, kind] == REG_SIZE
    assert not (w.alive & (w.reg == r)).any()


def test_losses_drop_morale():
    w = World(Settings(monsters=0))
    victims = np.flatnonzero(w.alive & (w.reg == 3))[:5]
    w.hp[victims] = -1
    w.step(DT)
    assert w.reg_morale[3] < 100 - 4 * 5 + 1


def test_closing_ranks_keeps_slots_compact():
    w = World(Settings(monsters=0))
    victims = np.flatnonzero(w.alive & (w.reg == 2))[:7]
    w.hp[victims] = -1
    for _ in range(10):
        w.step(DT)
    slots = np.sort(w.slot[w.alive & (w.reg == 2)])
    assert list(slots) == list(range(REG_SIZE - 7))


def test_delta_stream_reconstructs_positions():
    """Un client qui reçoit une keyframe puis des deltas connaît les positions à moins d'1 px près ; seules les
    unités très rapides (> 16 px entre deux snapshots) ont un léger retard, rattrapé ensuite (jamais de dérive)."""
    w = World(Settings(monsters=1500))
    c = Client()
    first = True
    for _ in range(25 * TICK_RATE):
        w.step(DT)
        if w.tick % 2 == 0:
            delta, key = w.snapshot(want_key=first)
            c.apply(key if first else delta)
            first = False
    assert (c.alive == w.alive).all()
    a = w.alive
    err = np.hypot(c.x[a] / 8 - w.x[a], c.y[a] / 8 - w.y[a])
    assert np.percentile(err, 99) < 1.0
    assert err.max() < 16.0
    assert (c.kind[a] == w.kind[a]).all()


def test_delta_is_much_smaller_than_keyframe():
    w = World(Settings(monsters=2000))
    for _ in range(10 * TICK_RATE):
        w.step(DT)
        if w.tick % 2 == 0:
            delta, key = w.snapshot(want_key=True)
    assert len(delta) < len(key) * 0.6


def _march(w: World, r: int, seconds: float = 40) -> None:
    for _ in range(int(seconds * TICK_RATE)):
        w.step(DT)
        if not w.reg_moving[r]:
            break


def test_drag_line_places_regiment_facing_forward():
    """Tracer de gauche à droite : le régiment se place au milieu du tracé, face vers le haut, large comme le tracé."""
    w = World(Settings(monsters=0))
    r = 0
    _only_regiments(w, [r])                        # (sinon le régiment d'archers posté là le gênerait)
    assert w.reg_owner[r] == 0
    done = w.order_line(0, [r], 1000, 1500, 1320, 1500)
    assert done == [r]
    _march(w, r)
    assert not w.reg_moving[r]
    assert abs(w.reg_cx[r] - 1160) < 1 and abs(w.reg_cy[r] - 1500) < 1
    assert abs(w.reg_face[r] - (-np.pi / 2)) < 1e-6           # vers le haut de l'écran
    assert w.reg_files[r] == 21                                  # 320 px / 16 + 1
    for _ in range(5 * TICK_RATE):                               # les soldats rejoignent leur place
        w.step(DT)
    members = np.flatnonzero(w.alive & (w.reg == r))
    # Face vers le haut : les rangs arrière sont EN DESSOUS du premier rang (40 soldats / 21 de large = 2 rangs)
    # (à ~2 px près : la poussée de foule décale un peu chacun de sa place)
    assert np.all(w.y[members] >= 1500 - 3)
    assert np.all(w.y[members] <= 1500 + SPACING_TEST + 3)
    assert np.all(np.abs(w.x[members] - 1160) <= 160 + 3)


SPACING_TEST = 16.0


def test_line_is_shared_between_regiments_without_crossing():
    w = World(Settings(monsters=0))
    regs = [0, 1]
    # Le régiment le plus haut à l'écran prend le haut d'un tracé vertical (pas de croisement)
    top, bottom = sorted(regs, key=lambda r: w.reg_cy[r])
    w.order_line(0, regs, 1300, 1000, 1300, 2000)
    assert w.reg_ty[top] < w.reg_ty[bottom]
    assert abs(w.reg_tx[top] - 1300) < 1e-6
    assert w.reg_tface[top] == pytest.approx(0.0)               # tracé vers le bas = face vers la droite (est)


def test_click_moves_group_keeping_width():
    w = World(Settings(monsters=0))
    files = int(w.reg_files[2])
    w.order_line(0, [2], 2000, 1600, 2000, 1600)
    assert w.reg_tfiles[2] == files
    face = np.arctan2(1600 - w.reg_cy[2], 2000 - w.reg_cx[2])
    assert w.reg_tface[2] == pytest.approx(face)


def test_orders_only_for_own_regiments_in_line():
    w = World(Settings(monsters=0))
    other = int(np.flatnonzero(w.reg_owner == 1)[0])
    assert w.order_line(0, [other], 1000, 1000, 1200, 1000) == []
    w.reg_morale[0] = -1
    w.step(DT)                                                   # le régiment 0 est en déroute
    assert w.order_line(0, [0], 1000, 1000, 1200, 1000) == []


def test_commanders_are_claimed_and_released():
    w = World(Settings(monsters=0))
    assert [w.claim_commander(n) for n in "abcde"] == [0, 1, 2, 3, None]
    w.release_commander(1)
    assert w.claim_commander("f") == 1
    assert w.players() == ["a", "f", "c", "d"]


# ---------------------------------------------------------------- étape 1b : mouvement crédible
def _only_regiments(w: World, keep: list[int]) -> None:
    """Retire du terrain tous les régiments sauf `keep` (scénarios de test) ; l'IA n'a plus d'or pour les racheter."""
    gone = w.alive & (w.team == 0) & ~np.isin(w.reg, keep)
    w.alive[gone] = False
    for r in np.flatnonzero(w.reg_state != REG_EMPTY):
        if r not in keep:
            w._free_regiment(int(r))
    w.vacant = [[] for _ in w.vacant]
    w.gold[:] = 0


def test_without_soldiers_the_horde_reaches_the_base():
    w = World(Settings(monsters=400, waves=0))
    _only_regiments(w, [])
    for _ in range(60 * TICK_RATE):
        w.step(DT)
    assert w.leaks > 100
    assert w.leak_kinds.sum() == w.leaks          # fuites comptées aussi par type (tools/diag.py)


def test_monster_goes_for_the_nearest_soldiers_not_the_base():
    w = World(Settings(monsters=0))
    r = 0
    _only_regiments(w, [r])
    # Un gobelin à 300 px du régiment, sur le côté (aller au QG l'éloignerait du régiment)
    ang = np.arctan2(w.reg_cy[r] - BASE_Y, w.reg_cx[r] - BASE_X) + np.pi / 2
    gx, gy = w.reg_cx[r] + 300 * np.cos(ang), w.reg_cy[r] + 300 * np.sin(ang)
    i = w._spawn(1, GOBLIN, gx, gy)
    for _ in range(3 * TICK_RATE):
        w.step(DT)
    assert np.hypot(w.x[i] - w.reg_cx[r], w.y[i] - w.reg_cy[r]) < 120


def test_smoothed_flow_never_points_into_a_wall():
    w = World(Settings(monsters=0))
    w.step(DT)
    free = ~w.blocked
    moving = free & (np.hypot(w.fdx, w.fdy) > 0.5)
    ci, cj = np.nonzero(moving)
    ni = np.clip(ci + np.round(w.fdx[moving]).astype(int), 0, w.blocked.shape[0] - 1)
    nj = np.clip(cj + np.round(w.fdy[moving]).astype(int), 0, w.blocked.shape[1] - 1)
    assert not w.blocked[ni, nj].any()


def _hold_line(w: World, regs: list[int], ax, ay, bx, by) -> None:
    _only_regiments(w, regs)
    w.order_line(0, regs, ax, ay, bx, by)
    for _ in range(60 * TICK_RATE):
        w.step(DT)
        if not w.reg_moving[regs].any():
            break
    for _ in range(4 * TICK_RATE):                 # les soldats rejoignent leur place
        w.step(DT)


def test_horde_does_not_pass_through_a_closed_line():
    """Deux régiments côte à côte (tracé vertical de x=1500, face à l'est) ; 200 gobelins chargent de l'est.
    Soldats invulnérables (pas de trou ouvert par un mort) : aucun monstre ne passe À TRAVERS la ligne, ni entre
    les deux régiments ; seuls ceux qui contournent un bout de la ligne peuvent arriver derrière."""
    w = World(Settings(monsters=0))
    regs = [0, 1]
    _hold_line(w, regs, 1500, 1100, 1500, 1900)
    w.hp[w.alive & (w.team == 0)] = 1e9
    rng = np.random.default_rng(3)
    for _ in range(200):
        w._spawn(1, GOBLIN, rng.uniform(1650, 1900), rng.uniform(1150, 1850))
    mons = np.flatnonzero(w.alive & (w.team == 1))
    behind = 0
    flanker = np.zeros(len(mons), dtype=bool)      # passés par un bout de la ligne : attaque de flanc, permise
    for _ in range(20 * TICK_RATE):
        w.step(DT)
        if (w.reg_state[regs] != REG_LINE).any():
            break
        flanker |= (w.y[mons] < 1090) | (w.y[mons] > 1910)
        # Derrière le 2e rang (x = 1484) avec une marge : seul un monstre passé À TRAVERS la ligne peut y être
        through = w.alive[mons] & ~flanker & (w.x[mons] < 1455)
        behind = max(behind, int(through.sum()))
    assert w.kills > 20                            # il y a bien eu combat
    assert behind == 0


def _place(w: World, r: int, ax, ay, bx, by) -> None:
    w.order_line(0, [r], ax, ay, bx, by)
    _march(w, r, 60)
    assert not w.reg_moving[r]


def test_regiments_do_not_walk_through_each_other():
    """Le régiment B doit passer de l'autre côté du régiment A, posté en travers de sa route : il le contourne
    (pas de superposition des soldats) et finit par arriver."""
    w = World(Settings(monsters=0))
    a, b = 0, 1
    _only_regiments(w, [a, b])
    _place(w, a, 1500, 1300, 1500, 1500)             # A : ligne verticale, en travers
    _place(w, b, 1150, 1330, 1150, 1470)             # B : à l'ouest de A, même hauteur
    for _ in range(3 * TICK_RATE):
        w.step(DT)
    w.order_line(0, [b], 1850, 1330, 1850, 1470)     # B doit passer à l'est de A
    closest = []
    for _ in range(60 * TICK_RATE):
        w.step(DT)
        sa = np.flatnonzero(w.alive & (w.reg == a))
        sb = np.flatnonzero(w.alive & (w.reg == b))
        d = np.hypot(w.x[sa][:, None] - w.x[sb][None, :], w.y[sa][:, None] - w.y[sb][None, :])
        closest.append(d.min())
        if not w.reg_moving[b]:
            break
    assert not w.reg_moving[b]                       # arrivé
    assert abs(w.reg_cx[b] - 1850) < 1
    assert np.percentile(closest, 5) > 10            # pas de superposition (à de rares bousculades près)


def test_regiment_walks_around_an_obstacle():
    """Rocher (2700-3000, 1250-1950) entre le régiment et son objectif : le centre du bloc le contourne."""
    w = World(Settings(monsters=0))
    r = 0
    _only_regiments(w, [r])
    _place(w, r, 2450, 1500, 2450, 1700)
    w.order_line(0, [r], 3300, 1500, 3300, 1700)
    assert w.reg_path[r]                             # un chemin avec points de passage a été calculé
    for _ in range(60 * TICK_RATE):
        w.step(DT)
        cx, cy = int(w.reg_cx[r] // 32), int(w.reg_cy[r] // 32)
        assert not w.blocked[cx, cy]
        if not w.reg_moving[r]:
            break
    assert not w.reg_moving[r]
    assert abs(w.reg_cx[r] - 3300) < 1 and abs(w.reg_cy[r] - 1600) < 1


def test_ai_commander_fills_a_breach_keeps_it_and_replaces_the_lost_regiment():
    """Un régiment IA bouche la brèche d'un voisin débandé et garde ce poste quand le débandé disparaît ; l'IA
    reforme les rescapés (ou rachète) un régiment qui va occuper le poste laissé vide."""
    w = World(Settings(monsters=0))
    c = 7                                            # lancier du commandant 1 (tenu par l'IA)
    c_owner, c_kind = int(w.reg_owner[c]), int(w.reg_kind[c])
    breach = (w.reg_tx[c], w.reg_ty[c])
    w.reg_morale[c] = -1
    for _ in range(2 * TICK_RATE):
        w.step(DT)
    cover = int(np.flatnonzero(w.reg_cover == c)[0])
    owner = int(w.reg_owner[cover])
    old_post = (w.home_x[cover], w.home_y[cover])
    assert KIND_STATS[w.reg_kind[cover], REACH] < 60                         # un régiment de mêlée
    assert (w.reg_tx[cover], w.reg_ty[cover]) == breach                      # il va boucher la brèche
    newcomer = -1
    for _ in range(120 * TICK_RATE):
        w.step(DT)
        here = np.flatnonzero((w.reg_state == REG_LINE) & (w.reg_owner == owner) & ~w.reg_moving
                              & (np.hypot(w.reg_cx - old_post[0], w.reg_cy - old_post[1]) < 1))
        if len(here):
            newcomer = int(here[0])
            break
    assert not (w.alive & (w.team == 0) & (w.reg_owner[w.reg] == c_owner) & (w.kind == c_kind)
                & (w.reg_state[w.reg] == REG_ROUT)).any()                     # les fuyards sont rentrés
    assert (w.home_x[cover], w.home_y[cover]) == breach                      # le remplaçant garde la brèche
    assert newcomer >= 0 and newcomer != cover                               # un régiment racheté tient l'ancien


def test_every_muster_spot_is_clear_at_the_start():
    """Aucun régiment de départ ne bloque une place d'armes (sinon cette caserne ne pourrait jamais rien sortir)."""
    from app.sim import MUSTER_CLEAR, OWNERS, _muster
    w = World(Settings(monsters=0))
    used = w.reg_state != REG_EMPTY
    for owner in range(OWNERS):
        for kind in range(4):
            mx, my, _ = _muster(owner, kind)
            assert np.hypot(w.reg_cx[used] - mx, w.reg_cy[used] - my).min() > MUSTER_CLEAR


def test_ai_reserve_fills_a_ranged_breach_without_thinning_the_line():
    """L'IA achète sa réserve (lanciers + archers) et la poste derrière la ligne ; quand des archers se débandent,
    c'est la réserve de tireurs qui prend leur place : aucun régiment de la ligne ne quitte son poste."""
    w = World(Settings(monsters=0))
    w.gold[:] = 1000
    start = np.flatnonzero(w.reg_state == REG_LINE)
    for _ in range(60 * TICK_RATE):                  # recrutement (30 s par régiment) puis marche jusqu'au poste
        w.step(DT)
    reserve = np.flatnonzero(w.reg_reserve)
    assert sorted(KIND_STATS[w.reg_kind[reserve], REACH] >= 60) == [False] * 4 + [True] * 4   # 1 + 1 par IA
    assert not w.reg_moving[reserve].any()
    c = 10                                           # archers du commandant 1
    assert KIND_STATS[w.reg_kind[c], REACH] >= 60
    w.reg_morale[c] = -1
    for _ in range(TICK_RATE):
        w.step(DT)
    cover = np.flatnonzero(w.reg_cover == c)
    assert len(cover) == 1 and w.reg_reserve[cover[0]]
    assert KIND_STATS[w.reg_kind[cover[0]], REACH] >= 60
    assert (w.reg_tx[cover[0]], w.reg_ty[cover[0]]) == (w.reg_tx[c], w.reg_ty[c])
    others = np.setdiff1d(start, [c])
    assert not w.reg_moving[others].any()           # la ligne ne se dégarnit pas


def test_ai_never_moves_a_human_commanders_regiments():
    w = World(Settings(monsters=0))
    for name in "abcd":
        w.claim_commander(name)                      # 4 joueurs : plus aucune IA
    w.reg_morale[7] = -1
    for _ in range(3 * TICK_RATE):
        w.step(DT)
    assert (w.reg_cover == -1).all()
    assert not w.reg_moving[np.flatnonzero(w.reg_state == REG_LINE)].any()


# ---------------------------------------------------------------- étape 1c : régiments dynamiques, or, casernes
def _reg_ids(buf: bytes) -> list[int]:
    head = np.frombuffer(buf, HEADER, 1)[0]
    return list(np.frombuffer(buf, REG_DTYPE, int(head["nreg"]), HEADER.itemsize)["id"])


def test_regiment_slots_are_freed_reused_and_capped():
    w = World(Settings(monsters=0))
    w.alive[w.reg == 3] = False
    w._free_regiment(3)
    w.step(DT)
    _, key = w.snapshot(want_key=True)
    ids = _reg_ids(key)
    assert 3 not in ids and len(ids) == 27              # seuls les régiments existants sont envoyés (+ 4 héros)
    assert w._new_regiment(0, 0, 1000, 1000, 0.0) == 3  # la place libre est réutilisée
    assert [w._new_regiment(0, 0, 1000, 1000, 0.0) >= 0 for _ in range(4)] == [True] * 4
    assert w._new_regiment(0, 0, 1000, 1000, 0.0) == -1  # 10 régiments : plafond du commandant atteint
    for _ in range(5 * TICK_RATE):                      # les places vides n'empêchent pas la simulation
        w.step(DT)


def test_gold_of_a_kill_is_shared_between_the_commanders_who_hit_it():
    w = World(Settings(monsters=0))
    a = int(np.flatnonzero(w.alive & (w.reg == 0))[0])          # soldat du commandant 0
    b = int(np.flatnonzero(w.alive & (w.reg == 6))[0])          # soldat du commandant 1
    w.gold[:] = 0
    m = w._spawn(1, 6, 1000, 1000)                              # un orc (5 pièces d'or)
    target = np.full(CAP, -1, dtype=np.int64)
    target[[a, b]] = m
    dead = np.zeros(CAP, dtype=bool)
    dead[m] = True
    w._share_gold(np.array([a, b]), target, dead)
    assert list(w.gold[:2]) == [2.5, 2.5]                       # deux frappeurs : moitié chacun
    w._share_gold(np.array([a]), target, dead)
    assert w.gold[0] == 7.5                                     # un seul frappeur : tout pour lui


def test_recruiting_a_regiment_from_the_barracks():
    w = World(Settings(monsters=0))
    assert w.gold[0] == 300
    assert w.recruit(0, 3)                                      # mages : 300 pièces
    assert w.gold[0] == 0
    assert not w.recruit(0, 0)                                  # plus assez d'or
    w.step(DT)
    b = w.barracks_of(0, 3)
    r = int(w.b_reg[b])
    assert r >= 0 and w.reg_state[r] == REG_REFORM and w.reg_kind[r] == 3
    for _ in range(9 * TICK_RATE):
        w.step(DT)
    assert 4 <= w.reg_alive[r] <= 5                             # les recrues sortent une par une (toutes les 2 s)
    for _ in range(round((REG_TIME - 8) * TICK_RATE)):
        w.step(DT)
    assert w.reg_state[r] == REG_LINE and w.reg_alive[r] == KIND_SIZE[3] == 15   # les mages sont 15
    assert (w.kind[w.alive & (w.reg == r)] == 3).all()         # régiment pur
    assert w.b_reg[b] == -1                                     # la caserne est libre


def test_recruit_queue_and_regiment_cap():
    w = World(Settings(monsters=0))
    w.gold[0] = 1e6
    assert [w.recruit(0, 0) for _ in range(5)] == [True] * 4 + [False]   # 6 + 4 = 10 régiments : plafond
    w2 = World(Settings(monsters=0))
    w2.gold[0] = 1e6
    _only_regiments(w2, [])
    w2.gold[0] = 1e6
    assert [w2.recruit(0, 1) for _ in range(6)] == [True] * 5 + [False]  # file de 5 au plus
    assert w2.gold[0] == 1e6 - 5 * 200


def test_survivors_reform_a_pure_regiment_even_if_incomplete():
    w = World(Settings(monsters=0))
    w.depot[0, :4] = [0, 0, 25, 0]
    assert w.form(0)
    assert not w.form(0)                                        # un seul à la fois
    r = int(w.forming[0])
    assert w.depot[0].sum() == 0 and not w.reg_mixed[r] and w.reg_kind[r] == 2
    for _ in range(5 * TICK_RATE):
        w.step(DT)
    assert w.reg_state[r] == REG_LINE and w.reg_alive[r] == 25  # pur, incomplet
    assert w.reg_morale[r] == 100 and w.forming[0] == -1


def test_mixed_regiment_is_slower_less_steady_with_melee_in_front():
    w = World(Settings(monsters=0))
    w.depot[1, :4] = [12, 0, 30, 5]                                 # 47 survivants : 40 pris, les plus nombreux d'abord
    assert w.form(1)
    r = int(w.forming[1])
    assert w.depot[1, :4].tolist() == [2, 0, 0, 5]                  # 30 archers + 10 épéistes ; le reste attend
    for _ in range(6 * TICK_RATE):
        w.step(DT)
    assert w.reg_state[r] == REG_LINE and w.reg_alive[r] == REG_SIZE and w.reg_mixed[r]
    assert w.reg_morale[r] == MIXED_MORALE
    assert w.reg_speed[r] == min(KIND_STATS[0, SPEED], KIND_STATS[2, SPEED])
    s = np.flatnonzero(w.alive & (w.reg == r))
    files = int(w.reg_files[r])
    front = s[w.slot[s] // files == 0]
    assert (w.kind[front] == 0).all()                           # 1er rang : les épéistes
    _, key = w.snapshot(want_key=True)
    head = np.frombuffer(key, HEADER, 1)[0]
    regs = np.frombuffer(key, REG_DTYPE, int(head["nreg"]), HEADER.itemsize)
    assert regs["kind"][regs["id"] == r][0] == MIXED            # le client affiche « mixte »
    w.reg_morale[r] = 60
    for _ in range(30 * TICK_RATE):
        w.step(DT)
    assert w.reg_morale[r] == MIXED_MORALE                      # le moral ne remonte pas au-delà de 70


# ---------------------------------------------------------------- récolte (le détail des ouvriers : test_workers.py)
def test_the_horde_flows_to_a_remote_deposit_and_its_income_stops():
    """Carte sans chemins : la carte de flux vise aussi les ouvriers. Une équipe seule sur un gisement lointain est
    trouvée et tuée ; plus une pièce n'arrive ensuite."""
    from app.sim import WARG
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")                      # commandant 0 : ses ouvriers n'obéissent qu'à nous
    d = 4                                            # gisement du no man's land
    crew = [w._new_worker(0) for _ in range(4)]
    assert w.order_workers(0, crew, "mine", d) == 4
    w.gold[0] = 0
    for _ in range(90 * TICK_RATE):                  # sans horde, il rapporte
        w.step(DT)
        if w.gold[0] > 0:
            break
    assert w.gold[0] > 0
    for u in crew:                                   # toute l'équipe est au gisement
        w.x[u], w.y[u], w.w_cargo[u] = w.dep[d, 0], w.dep[d, 1], 0
        w._mine(u, d)
    # au sud du gisement : pour aller droit au QG ou à la ligne, la meute lui tournerait le dos
    # (des loups : les seuls au sol à courir plus vite qu'un ouvrier chargé)
    pack = [w._spawn(1, WARG, w.dep[d, 0] + 10 * (i % 5), w.dep[d, 1] + 150 + 10 * (i // 5))
            for i in range(40)]
    assert min(pack) >= 0
    for _ in range(30 * TICK_RATE):
        w.step(DT)
        if not len(w.workers_of(0)):
            break
    assert not len(w.workers_of(0))
    w.alive[w.team == 1] = False                     # (l'or des monstres tués ne compte pas ici)
    g = w.gold[0]
    for _ in range(5 * TICK_RATE):
        w.step(DT)
    assert w.gold[0] == pytest.approx(g)             # plus de revenu


def test_ai_workers_mine_the_sheltered_deposits():
    """L'IA envoie ses ouvriers au plus près du QG, jamais dans le no man's land."""
    from app.content.workers import HOME_DEPOSIT_R
    w = World(Settings(monsters=0, workers=5))
    for u in w.workers_of(1).tolist():               # désœuvrés : elle les renvoie à la récolte
        w.order_workers(1, [u], "stop")
    for _ in range(40 * TICK_RATE):
        w.step(DT)
    used = np.unique(w.w_dep[w.alive & (w.team == 2)])
    assert used.min() >= 0 and (w.dep_dist[used] < HOME_DEPOSIT_R).all()
    assert (np.hypot(w.dep[used, 0] - BASE_X, w.dep[used, 1] - BASE_Y) < 900).all()
    assert (w.ore_gold > 0).all()


# ---------------------------------------------------------------- étape 1e : vagues, QG, fin de partie
def test_waves_grow_and_change_composition():
    from app.sim import wave_plan
    sizes = [wave_plan(n)[1] for n in range(1, 21)]
    plain = [sizes[n - 1] for n in range(1, 21) if n % 5 != 0]
    assert plain == sorted(plain) and plain[0] < plain[-1]          # la difficulté croît
    assert wave_plan(5)[0] == "Nuée" and wave_plan(5)[2][0] > 0.8    # nuée de rats
    # Volants (17/12) : aucun avant la vague 6, puis quelques-uns seulement (harcèlement, pas une vague entière)
    fly = [wave_plan(n)[2][3] for n in range(1, 21)]
    assert fly[:5] == [0.0] * 5 and all(0 < f <= 0.05 for n, f in enumerate(fly, 1) if n >= 6 and n % 5)
    assert {wave_plan(n)[0] for n in range(1, 21)} == {"Vague", "Nuée"}
    assert wave_plan(3, difficulty=2.0)[1] == 2 * wave_plan(3)[1]
    for n in range(1, 21):
        assert wave_plan(n)[2].sum() == pytest.approx(1.0)


def test_pause_then_wave_then_pause_and_monsters_hurt_the_hq():
    from app.sim import BASE_HP, FIRST_PAUSE, RAT
    w = World(Settings(monsters=2000, waves=3))
    assert w.phase == "pause" and w.wave == 0
    for _ in range(int((FIRST_PAUSE + 1) * TICK_RATE)):
        w.step(DT)
    assert w.phase == "wave" and w.wave == 1
    assert (w.alive & (w.team == 1)).any()                           # la vague arrive
    m = w._spawn(1, RAT, BASE_X + 10, BASE_Y)                        # un rat sur le QG
    w.step(DT)
    assert not w.alive[m] and w.base_hp == BASE_HP - 1
    w.alive[w.team == 1] = False                                     # la vague est vaincue
    w.wave_left = 0
    w.step(DT)
    assert w.phase == "pause" and w.wave == 1
    assert w.game_state()["next"][0] in ("Vague", "Nuée", "Volants")


def test_hq_falls_then_a_new_game_starts_and_players_keep_their_commander():
    from app.sim import END_PAUSE
    w = World(Settings(monsters=0, waves=20))
    w.claim_commander("joueur")
    w.gold[0] = 5000
    w.base_hp = 0
    w.step(DT)
    assert w.phase == "lost"
    tick = w.tick
    for _ in range(int((END_PAUSE + 1) * TICK_RATE)):
        w.step(DT)
    assert w.phase == "pause" and w.wave == 0 and w.base_hp > 0 and w.games == 1
    assert w.humans == {0: "joueur"} and w.gold[0] < 5000             # tout recommence, le joueur reste
    assert w.tick > tick                                             # le compteur de pas continue (réseau)


def test_last_wave_held_is_a_victory():
    w = World(Settings(monsters=0, waves=2))
    w.phase, w.wave, w.wave_left = "wave", 2, 0
    w.step(DT)
    assert w.phase == "won"


def test_a_straggler_cannot_stall_the_game():
    """Un monstre hors d'atteinte ne bloque pas la partie : la pause démarre WAVE_TIMEOUT s après le dernier lâché."""
    from app.sim import RAT, WAVE_TIMEOUT
    w = World(Settings(monsters=2000, waves=20))
    w.phase, w.wave, w.wave_left = "wave", 1, 0
    m = w._spawn(1, RAT, 4790, 3190)                                 # un traînard coincé dans un coin
    for _ in range(int((WAVE_TIMEOUT - 5) * TICK_RATE)):
        w.x[m], w.y[m] = 4790, 3190
        w.step(DT)
    assert w.phase == "wave"
    for _ in range(10 * TICK_RATE):
        w.step(DT)
    assert w.phase == "pause"


def test_bats_fly_over_the_crowd_to_the_backline():
    """Une chauve-souris qui arrive sur une ligne n'est pas bloquée par la poussée de la foule (elle la survole vers les
    tireurs de l'arrière) ; si elle descend mordre un soldat, la mêlée peut la frapper (jamais intouchable)."""
    from app.sim import BAT
    w = World(Settings(monsters=0, waves=0))
    r = int(np.flatnonzero(w.reg_kind == 0)[0])                      # épéistes de la ligne de mêlée
    b = w._spawn(1, BAT, w.reg_cx[r] + 60, w.reg_cy[r])
    x0 = float(w.x[b])
    for _ in range(3 * TICK_RATE):
        w.step(DT)
    for _ in range(10 * TICK_RATE):
        w.step(DT)
    bats = w.alive & (w.kind == BAT)                                 # (sa place a pu être reprise par une recrue)
    assert not (bats & (w.x > x0 - 300)).any()                       # elle a passé la ligne ou elle est morte


def test_bats_hunt_the_nearest_archers_not_the_hq():
    """Volants (17/12) : ils visent le régiment de TIREURS en ligne le plus proche ; le QG seulement s'il ne reste
    aucun soldat en ligne."""
    from app.sim import BAT, REACH
    w = World(Settings(monsters=0, waves=0))
    bx, by = 2000.0, 600.0                                            # au nord-est, au-dessus de la ligne de mêlée
    ranged = np.flatnonzero((w.reg_state == REG_LINE) & (w.ks[w.reg_kind, REACH] >= 60) & ~w.reg_hero)
    r = int(ranged[np.argmin(np.hypot(w.reg_cx[ranged] - bx, w.reg_cy[ranged] - by))])   # tireurs les plus proches
    melee = np.flatnonzero((w.reg_state == REG_LINE) & (w.ks[w.reg_kind, REACH] < 60) & ~w.reg_hero)
    assert np.hypot(w.reg_cx[melee] - bx, w.reg_cy[melee] - by).min() < np.hypot(w.reg_cx[r] - bx, w.reg_cy[r] - by)
    b = w._spawn(1, BAT, bx, by)
    d0 = np.hypot(w.x[b] - w.reg_cx[r], w.y[b] - w.reg_cy[r])
    for _ in range(4 * TICK_RATE):
        w.step(DT)
    assert w.alive[b] and np.hypot(w.x[b] - w.reg_cx[r], w.y[b] - w.reg_cy[r]) < d0 - 250
    gx, gy = w._flier_goals(np.array([bx]), np.array([by]))
    assert (gx[0], gy[0]) == (w.reg_cx[r], w.reg_cy[r])               # pas la mêlée, pourtant plus proche
    _only_regiments(w, [])
    gx, gy = w._flier_goals(np.array([3000.0]), np.array([900.0]))
    assert (gx[0], gy[0]) == (w.bx, w.by)                             # plus personne en ligne : le QG


# ---------------------------------------------------------------- étape 1e-2 : renforts, IA qui dépense
def test_reinforcing_a_regiment_brings_recruits_from_its_barracks():
    from app.sim import REG_COST
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    r = 0
    w.hp[np.flatnonzero(w.alive & (w.reg == r))[:10]] = -1          # 10 morts
    w.step(DT)
    w.reg_morale[r] = 100
    w.gold[0] = 1000
    assert w.reinforce(0, [r, 99, 6]) == 10                          # 99 : invalide ; 6 : pas à ce commandant
    assert w.gold[0] == pytest.approx(1000 - 10 * REG_COST[w.reg_kind[r]] / REG_SIZE)
    assert w.reinforce(0, [r]) == 0                                  # déjà commandés
    for _ in range(15 * TICK_RATE):
        w.step(DT)
    assert w.reg_alive[r] == REG_SIZE and w.reg_state[r] == REG_LINE and not w.reg_todo[r]


def test_reinforcements_not_yet_out_are_refunded_if_the_regiment_routs():
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    w.hp[np.flatnonzero(w.alive & (w.reg == 0))[:20]] = -1
    w.step(DT)
    w.reg_morale[0] = 100
    w.gold[0] = 1000
    w.reinforce(0, [0])
    w.reg_morale[0] = -1
    w.step(DT)
    assert w.reg_state[0] == REG_ROUT and w.gold[0] > 1000 - 2 * 5  # au plus 1 ou 2 sortis avant la déroute


def test_ai_spends_its_gold_reinforcing_its_weakest_regiment():
    w = World(Settings(monsters=0, waves=0))
    r = 7                                                            # lanciers du commandant 1 (IA)
    w.hp[np.flatnonzero(w.alive & (w.reg == r))[:15]] = -1
    w.vacant[1] = []                                                 # réserves déjà achetées
    w.gold[1] = 500
    for _ in range(TICK_RATE):
        w.step(DT)
    w.reg_morale[r] = 100
    for _ in range(15 * TICK_RATE):
        w.step(DT)
    assert w.reg_alive[r] == REG_SIZE and w.gold[1] < 500


def test_a_rich_ai_buys_archers_to_guard_the_hq():
    from app.sim import AI_GUARDS, ARCHER, GUARD_R
    w = World(Settings(monsters=0, waves=0))
    w.gold[1:] = 5000
    for _ in range(110 * TICK_RATE):                 # la réserve (30 s) puis les 2 gardes l'un après l'autre
        w.step(DT)
    assert w.guards[1:].tolist() == [AI_GUARDS] * 3 and w.guards[0] == 0     # le commandant 0 n'est pas riche
    near = (w.reg_state == REG_LINE) & (np.hypot(w.reg_cx - BASE_X, w.reg_cy - BASE_Y) < GUARD_R + 5)
    assert (w.reg_kind[near] == ARCHER).sum() >= 3 * AI_GUARDS - 1             # (le dernier peut encore marcher)
    used = w.reg_state != REG_EMPTY
    assert max(int((used & (w.reg_owner == o) & ~w.reg_hero).sum()) for o in range(4)) <= 10   # héros en plus


# ---------------------------------------------------------------- étape 1d : moral riche, charge, zone
def _attack_from(angle_offset: float) -> float:
    """Moral perdu en 3 s par le régiment 0 quand 12 orcs immortels le frappent depuis `angle_offset` (radians,
    0 = de face). Les pertes sont neutralisées (soldats immortels) pour ne mesurer que la pression."""
    from app.sim import ORC
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    r = 0
    f = w.reg_face[r] + angle_offset
    sold = np.flatnonzero(w.alive & (w.reg == r))
    cx, cy = w.x[sold].mean(), w.y[sold].mean()
    for i in range(12):
        side = (i - 6) * 10
        m = w._spawn(1, ORC, cx + np.cos(f) * 60 + np.sin(f) * side, cy + np.sin(f) * 60 - np.cos(f) * side)
        w.hp[m] = 1e9
    for _ in range(3 * TICK_RATE):
        w.hp[sold] = 1e9
        w.step(DT)
    return 100.0 - float(w.reg_morale[r])


def test_attacks_from_the_rear_cost_more_morale_than_from_the_front():
    front, flank, rear = _attack_from(0.0), _attack_from(np.pi / 2), _attack_from(np.pi)
    assert front < 0.01 < flank < rear


def test_a_rout_makes_neighbours_panic_once_and_the_chain_stops(monkeypatch):
    from app.content.factions import royaume
    from app.sim import PANIC_HIT, PANIC_R
    monkeypatch.setattr(royaume, "compute_links", lambda *a: [])  # la panique seule, sans liens (test_royaume.py)
    w = World(Settings(monsters=0, waves=0))
    for name in "abcd":
        w.claim_commander(name)                                   # pas d'IA qui bouge les régiments
    line = np.flatnonzero(w.reg_state == REG_LINE)
    w.reg_morale[line] = PANIC_HIT + 5                            # tout le monde est fragile
    w.reg_morale[0] = -1
    for _ in range(2 * TICK_RATE):
        w.step(DT)
    routed = set(np.flatnonzero(w.reg_state == REG_ROUT).tolist())
    assert routed == {0}                                          # la panique n'a fait fuir personne d'autre
    near = [r for r in line if r != 0 and np.hypot(w.reg_cx[r] - w.reg_cx[0], w.reg_cy[r] - w.reg_cy[0]) < PANIC_R]
    assert near and all(w.reg_morale[r] < 10 for r in near)       # mais les voisins ont été ébranlés
    assert w.events and w.events[0]["reason"] == "pertes" and w.events[0]["owner"] == 0


def test_a_rout_reason_is_the_cause_that_cost_the_most_morale():
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    w.reg_loss[0] = [5.0, 2.0, 40.0]
    w.reg_morale[0] = -1
    w.step(DT)
    assert w.events[-1]["reason"] == "panique"


def test_a_charge_needs_a_run_before_contact():
    from app.sim import CHARGE_MULT, CHARGE_RUN, ORC
    def contact(run: float) -> float:
        w = World(Settings(monsters=0, waves=0))
        w.claim_commander("joueur")
        r = 0
        w.reg_run[r], w.reg_idle[r] = run, 0.0
        s = int(np.flatnonzero(w.alive & (w.reg == r))[0])
        m = w._spawn(1, ORC, w.x[s] + np.cos(w.reg_face[r]) * 15, w.y[s] + np.sin(w.reg_face[r]) * 15)
        w.hp[m] = 1e6
        for _ in range(10):
            w.step(DT)
        return 1e6 - w.hp[m]
    walk, charge = contact(0.0), contact(CHARGE_RUN + 0.1)
    assert walk > 0 and charge > walk * (CHARGE_MULT - 1)


def test_mage_spells_hit_the_whole_zone():
    from app.sim import MAGE, RAT, SPLASH_CELL
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    mage = int(np.flatnonzero(w.alive & (w.kind == MAGE))[0])
    cx = (w.x[mage] + 100) // SPLASH_CELL * SPLASH_CELL + SPLASH_CELL / 2   # centre d'une case de zone
    cy = w.y[mage] // SPLASH_CELL * SPLASH_CELL + SPLASH_CELL / 2
    rats = [w._spawn(1, RAT, cx + dx, cy + dy) for dx, dy in [(0, 0), (8, 8), (-8, 6), (6, -9)]]
    for m in rats:
        w.hp[m] = 1e6
    w.step(DT)
    hurt = [1e6 - w.hp[m] for m in rats]
    assert sum(h > 0 for h in hurt) >= 3                           # la zone en touche plusieurs
    far = w._spawn(1, RAT, 4790, 3190)                               # un monstre au coin opposé de la carte
    w.step(DT)                                                       # (bug corrigé : index de case hors limites)
    assert w.alive[far] and w.hp[far] == pytest.approx(KIND_STATS[RAT, 1])


# ---------------------------------------------------------------- étape 2c : tirs visibles
def test_archers_send_visible_shots_at_their_target():
    """Un archer qui a une cible « tire » une fois par période : le delta transmet (tireur, point visé). La
    keyframe n'en contient pas, et une unité de mêlée ne tire jamais."""
    from app.sim import ARCHER, RAT, SHOT_PERIOD
    w = World(Settings(monsters=0, waves=0))
    w.claim_commander("joueur")
    archer = int(np.flatnonzero(w.alive & (w.kind == ARCHER))[0])
    rat = w._spawn(1, RAT, w.x[archer] + 120, w.y[archer])
    w.hp[rat] = 1e6
    c = Client()
    _, key = w.snapshot(want_key=True)
    c.apply(key)
    assert c.shots == []
    for _ in range(int(3 * TICK_RATE)):
        w.step(DT)
        if w.tick % 2 == 0:
            delta, _ = w.snapshot()
            c.apply(delta)
    mine = [s for s in c.shots if s[0] == archer]
    period = SHOT_PERIOD[ARCHER]
    assert 3 / (period * 1.25) - 1 <= len(mine) <= 3 / (period * 0.75) + 1
    assert all(abs(x - w.x[rat]) < 80 and abs(y - w.y[rat]) < 80 for _, x, y in mine)
    assert all(SHOT_PERIOD[w.kind[i]] > 0 for i, _, _ in c.shots)


def test_gold_of_a_kill_is_shared_between_its_attackers():
    w = World(Settings(monsters=0))
    a = int(np.flatnonzero(w.alive & (w.reg == 0))[0])          # soldat du commandant 0
    b = int(np.flatnonzero(w.alive & (w.reg == 6))[0])          # soldat du commandant 1
    target = np.full(CAP, -1, dtype=np.int64)
    dead = np.zeros(CAP, dtype=bool)
    for _ in range(3):                                          # 3 orcs : deux frappés à deux, un par le seul 0
        m = w._spawn(1, 6, 1000, 1000)
        target[[a, b]] = m
        dead[:] = False
        dead[m] = True
        w._share_gold(np.array([a, b]), target, dead)
    w._share_gold(np.array([a]), target, dead)
    assert list(w.gold_earned[:2]) == [2.5 * GOLD_BY_KIND[6], 1.5 * GOLD_BY_KIND[6]]


def test_game_result_is_published_once_for_the_players():
    w = World(Settings(monsters=0, waves=2))
    w.claim_commander("Alice")
    w.scores.kills[0, 0], w.scores.kills[1, 0] = 41.6, 99                # le commandant 1 est une IA : pas de bilan
    w.phase, w.wave, w.wave_left = "wave", 2, 0
    w.step(DT)
    assert w.phase == "won"
    assert w.pop_result() == {"won": True, "wave": 2, "kills": {0: 42}, "extra": False, "held": False, "players": 1,
                              "ranked": False}
    assert w.pop_result() is None                                # une seule fois
    w2 = World(Settings(monsters=0, waves=20))
    w2.claim_commander("Bob")
    w2.wave, w2.base_hp = 7, 0
    w2.step(DT)
    lost = w2.pop_result()
    assert (lost["won"], lost["wave"], lost["kills"]) == (False, 7, {0: 0})


# ---------------------------------------------------------------- étape 4a : factions
def test_dwarf_commanders_start_and_recruit_from_their_own_barracks():
    from app.sim import FACTIONS, GUN, OWNERS, SWORD, WARDEN, _muster
    w = World(Settings(monsters=0, factions=("nains",) * OWNERS))
    assert set(w.reg_kind[(w.reg_state == REG_LINE) & ~w.reg_hero].tolist()) == set(FACTIONS["nains"]["start"])
    w.gold[0] = 1000
    assert not w.recruit(0, SWORD)                               # pas d'épéistes chez les nains
    assert w.recruit(0, GUN)
    w.step(DT)
    r = int(w.b_reg[w.barracks_of(0, GUN)])
    assert r >= 0 and w.reg_kind[r] == GUN
    slot = FACTIONS["nains"]["roster"].index(GUN)
    assert (w.reg_cx[r], w.reg_cy[r]) == pytest.approx(_muster(0, slot)[:2])
    assert tuple(w.reg_door[r]) == pytest.approx(w.barracks[1][:2])      # l'arquebuserie : 2e modèle des nains
    assert w._roster_kind(0, SWORD) == WARDEN                    # un poste IA d'épéistes : des gardiens à la place


def test_knights_muster_beside_the_reform_square_if_it_is_busy():
    from app.sim import KNIGHT, MUSTER_CLEAR
    w = World(Settings(monsters=0))
    w.gold[0] = 2000
    w.depot[0, 0] = 30
    assert w.form(0)                                              # des survivants occupent la place de reformation
    assert w.recruit(0, KNIGHT)
    w.step(DT)
    r = int(w.b_reg[w.barracks_of(0, KNIGHT)])
    assert r >= 0 and w.queued(0) == 0                            # la recrue sort quand même, au plus proche libre
    f = int(w.forming[0])
    assert math.hypot(w.reg_cx[r] - w.reg_cx[f], w.reg_cy[r] - w.reg_cy[f]) >= MUSTER_CLEAR


def test_a_player_gets_a_commander_of_the_faction_he_picked():
    w = World(Settings(monsters=0, factions=("royaume", "nains", "royaume", "nains")))
    assert w.claim_commander("A", "nains") == 1
    assert w.claim_commander("B", "nains") == 3
    assert w.claim_commander("C", "nains") == 0                  # plus de nains libres : le 1er libre change de camp
    assert w.faction == ["nains", "nains", "royaume", "nains"]
    assert w.claim_commander("D") == 2 and w.faction[2] == "royaume"
    w.restart()
    assert w.faction == ["nains", "nains", "royaume", "nains"]   # gardées d'une partie à l'autre


def test_shield_wardens_lose_half_as_much_morale_per_death():
    from app.sim import SWORD, WARDEN
    w = World(Settings(monsters=0, factions=("royaume", "nains", "royaume", "nains")))
    sw = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == SWORD))[0])
    wd = int(np.flatnonzero((w.reg_owner == 1) & (w.reg_kind == WARDEN))[0])
    for r in (sw, wd):
        w.hp[np.flatnonzero(w.alive & (w.reg == r))[:4]] = -1      # 4 morts dans chaque régiment
    w.step(DT)
    lost_sw, lost_wd = 100 - w.reg_morale[sw], 100 - w.reg_morale[wd]
    assert lost_wd == pytest.approx(lost_sw / 2 * 40 / 30, abs=0.5)    # 30 gardiens : chaque mort pèse 40/30


def test_counters_arquebusiers_hit_orcs_twice_as_hard():
    from app.sim import BONUS, GUN, ORC, OWNERS, RAT
    w = World(Settings(monsters=0, factions=("nains",) * OWNERS))
    gun = int(np.flatnonzero(w.alive & (w.kind == GUN))[0])
    w.alive[(w.team == 0) & (np.arange(CAP) != gun)] = False        # seul l'arquebusier reste
    hits = {}
    for k in (RAT, ORC):
        m = w._spawn(1, k, w.x[gun] + 100, w.y[gun])
        w.hp[m] = hp0 = 1e6
        w.shot_t[gun] = 99.0                                        # arme chargée : une balle
        w.step(DT)
        hits[k] = hp0 - w.hp[m]
        w.alive[m] = False
    assert BONUS[GUN, ORC] == 2.0
    assert hits[ORC] == pytest.approx(2 * hits[RAT])


def test_elite_regiments_have_fewer_soldiers_but_the_same_strength():
    """Effectifs variables : 15 cavaliers / mages, 30 gardiens / arquebusiers, 40 pour les autres ; PV et dégâts par
    soldat augmentent dans la même proportion (la force du régiment ne change pas)."""
    from app.content.units import KIND_STATS as KS
    from app.sim import GUN, KNIGHT, MAGE, SPEAR, SWORD, WARDEN
    assert [int(KIND_SIZE[k]) for k in (SWORD, SPEAR, MAGE, KNIGHT, WARDEN, GUN)] == [40, 40, 15, 15, 30, 30]
    assert KS[KNIGHT, 1] * KIND_SIZE[KNIGHT] == pytest.approx(130.0 * 40)
    w = World(Settings(monsters=0, factions=("royaume", "nains", "royaume", "nains")))
    for r in np.flatnonzero(w.reg_state == REG_LINE):
        if w.reg_hero[r]:
            continue
        n = int((w.alive & (w.reg == r)).sum())
        assert n == w.reg_cap[r] == KIND_SIZE[w.reg_kind[r]]
    w.step(DT)
    mages = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == MAGE))[0])
    assert w.reg_alive[mages] == 15


def test_reinforcing_and_refunding_use_the_regiment_size():
    from app.sim import MAGE
    w = World(Settings(monsters=0))
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == MAGE))[0])
    w.hp[np.flatnonzero(w.alive & (w.reg == r))[:5]] = -1
    w.step(DT)
    w.gold[0] = 1000
    assert w.reinforce(0, [r]) == 5                             # 5 manquants sur 15
    assert w.gold[0] == pytest.approx(1000 - 5 * 300 / 15)      # 20 pièces par mage


def test_a_depot_of_mages_forms_a_pure_regiment_of_15_and_a_mixed_one_stays_at_40():
    from app.sim import MAGE, SPEAR
    w = World(Settings(monsters=0))
    w.depot[0, :] = 0
    w.depot[0, MAGE] = 30
    assert w.form(0)
    r = int(w.forming[0])
    assert len(w.reg_todo[r]) == 15 and w.reg_cap[r] == 15 and w.depot[0, MAGE] == 15
    w = World(Settings(monsters=0))
    w.depot[0, :] = 0
    w.depot[0, MAGE], w.depot[0, SPEAR] = 20, 30
    assert w.form(0)
    r = int(w.forming[0])
    assert len(w.reg_todo[r]) == 40 and w.reg_cap[r] == 40 and w.reg_mixed[r]
