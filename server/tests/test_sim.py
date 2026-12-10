"""Tests de la simulation de masse (étape 0) et du protocole binaire."""
from __future__ import annotations

import numpy as np
import pytest

from app.sim import (
    BASE_X,
    BASE_Y,
    CAP,
    GOBLIN,
    HEADER,
    KIND_STATS,
    REACH,
    REG_DTYPE,
    REG_LINE,
    REG_REFORM,
    REG_ROUT,
    REG_SIZE,
    SNAP_DTYPE,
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

    def apply(self, buf: bytes) -> None:
        head = np.frombuffer(buf, HEADER, 1)[0]
        off = HEADER.itemsize + int(head["nreg"]) * REG_DTYPE.itemsize
        if head["type"] == 1:
            rec = np.frombuffer(buf, SNAP_DTYPE, int(head["count"]), off)
            self.alive[:] = False
        else:
            mask = np.unpackbits(np.frombuffer(buf, np.uint8, CAP // 8, off)).astype(bool)
            off += CAP // 8
            rec = np.frombuffer(buf, SNAP_DTYPE, int(head["count"]), off)
            off += rec.nbytes
            is_new = np.zeros(CAP, dtype=bool)
            is_new[rec["id"]] = True
            moved = np.flatnonzero(mask & self.alive & ~is_new)
            body = np.frombuffer(buf, np.uint8, len(moved) * 3, off).reshape(-1, 3)
            self.x[moved] += body[:, 0].view(np.int8)
            self.y[moved] += body[:, 1].view(np.int8)
            self.flags[moved] = body[:, 2]
            self.alive[:] = mask
        ids = rec["id"].astype(np.int64)
        self.alive[ids] = True
        self.x[ids], self.y[ids] = rec["x"], rec["y"]
        self.kind[ids], self.flags[ids] = rec["kind"], rec["flags"]


def test_world_runs_with_thousands_of_units():
    w = World(Settings(monsters=2000))
    for _ in range(30 * TICK_RATE):
        w.step(DT)
    soldiers, monsters = w.counts()
    assert soldiers > 300
    assert monsters > 1000
    assert np.isfinite(w.x[w.alive]).all() and np.isfinite(w.y[w.alive]).all()


def test_monsters_flow_towards_the_base():
    w = World(Settings(monsters=300))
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


def test_broken_regiment_routs_to_base_then_reforms():
    w = World(Settings(monsters=0))
    r = 0
    w.reg_morale[r] = -1.0
    w.step(DT)
    assert w.reg_state[r] == REG_ROUT
    members = np.flatnonzero(w.alive & (w.reg == r))
    assert len(members) == REG_SIZE
    for _ in range(40 * TICK_RATE):
        w.step(DT)
        if w.reg_state[r] != REG_ROUT:
            break
    assert w.reg_state[r] == REG_REFORM          # tous rentrés au QG
    for _ in range(30 * TICK_RATE):
        w.step(DT)
        if w.reg_state[r] == REG_LINE:
            break
    assert w.reg_state[r] == REG_LINE
    assert int((w.alive & (w.reg == r)).sum()) == REG_SIZE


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


def test_reformed_regiment_marches_back_to_its_last_order():
    w = World(Settings(monsters=0))
    w.order_line(0, [0], 1000, 1200, 1200, 1200)
    _march(w, 0)
    w.reg_morale[0] = -1
    for _ in range(90 * TICK_RATE):
        w.step(DT)
        if w.reg_state[0] == REG_LINE and not w.reg_moving[0]:
            break
    assert w.reg_state[0] == REG_LINE
    assert abs(w.reg_cx[0] - 1100) < 1 and abs(w.reg_cy[0] - 1200) < 1


def test_commanders_are_claimed_and_released():
    w = World(Settings(monsters=0))
    assert [w.claim_commander(n) for n in "abcde"] == [0, 1, 2, 3, None]
    w.release_commander(1)
    assert w.claim_commander("f") == 1
    assert w.players() == ["a", "f", "c", "d"]


# ---------------------------------------------------------------- étape 1b : mouvement crédible
def _only_regiments(w: World, keep: list[int]) -> None:
    """Retire du terrain tous les soldats sauf ceux des régiments `keep` (scénarios de test)."""
    gone = w.alive & (w.team == 0) & ~np.isin(w.reg, keep)
    w.alive[gone] = False


def test_without_soldiers_the_horde_reaches_the_base():
    w = World(Settings(monsters=400))
    _only_regiments(w, [])
    for _ in range(60 * TICK_RATE):
        w.step(DT)
    assert w.leaks > 100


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


def _rout_and_watch(w: World, c: int, seconds: float = 90):
    """Débande le régiment c ; renvoie le régiment qui a bouché la brèche (ou -1) et ce qu'il est devenu."""
    w.reg_morale[c] = -1
    cover = -1
    for _ in range(int(seconds * TICK_RATE)):
        w.step(DT)
        if cover < 0 and (w.reg_cover == c).any():
            cover = int(np.flatnonzero(w.reg_cover == c)[0])
        if cover >= 0 and w.reg_state[c] == REG_LINE and not w.reg_moving[c] and not w.reg_moving[cover]:
            break
    return cover


def test_ai_commander_fills_a_breach_then_goes_back():
    w = World(Settings(monsters=0))
    c = 7                                            # lancier du commandant 1 (tenu par l'IA)
    home = {r: (w.reg_tx[r], w.reg_ty[r]) for r in range(24)}
    breach = (w.reg_tx[c], w.reg_ty[c])
    w.reg_morale[c] = -1
    for _ in range(2 * TICK_RATE):
        w.step(DT)
    cover = int(np.flatnonzero(w.reg_cover == c)[0])
    assert KIND_STATS[w.reg_kind[cover], REACH] < 60                         # un régiment de mêlée
    assert (w.reg_tx[cover], w.reg_ty[cover]) == breach                      # il va boucher la brèche
    _rout_and_watch(w, c)
    assert w.reg_state[c] == REG_LINE                                        # le débandé est revenu
    assert w.reg_cover[cover] == -1
    assert abs(w.reg_cx[cover] - home[cover][0]) < 1 and abs(w.reg_cy[cover] - home[cover][1]) < 1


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
    assert 3 not in ids and len(ids) == 23              # seuls les régiments existants sont envoyés
    assert w._new_regiment(0, 0, 1000, 1000, 0.0) == 3  # la place libre est réutilisée
    assert [w._new_regiment(0, 0, 1000, 1000, 0.0) >= 0 for _ in range(4)] == [True] * 4
    assert w._new_regiment(0, 0, 1000, 1000, 0.0) == -1  # 10 régiments : plafond du commandant atteint
    for _ in range(5 * TICK_RATE):                      # les places vides n'empêchent pas la simulation
        w.step(DT)
