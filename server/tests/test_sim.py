"""Tests de la simulation de masse (étape 0) et du protocole binaire."""
from __future__ import annotations

import numpy as np

from app.sim import (
    BASE_X,
    BASE_Y,
    CAP,
    HEADER,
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
