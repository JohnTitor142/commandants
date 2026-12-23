"""Chemins de la horde tracés à la main (`paths` des cartes) : format et validation, avertissements de l'éditeur,
monstres qui suivent leur couloir, aggro vers un ouvrier proche (pas vers un lointain), plus aucun recalcul de la carte
de flux en partie."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.content.maps import load, parse, path_warnings
from app.sim import TICK_RATE, Settings, World, map_preview

# Arrivée en haut à droite ; le chemin descend le long du bord droit puis tourne vers le QG.
SPEC = {"base": [2400, 1600], "spawns": [[4500, 300, 30, 30]],
        "deposits": [[4300, 900, 2], [3700, 900, 2]],         # à 200 px du couloir / à 800 px
        "sectors": {"facing": 0, "arc": 120},
        "paths": [{"points": [[4500, 300], [4500, 1500], [3500, 1500]], "width": 200}]}


def _world(monkeypatch, spec=SPEC, **kw) -> World:
    m = parse("essai", spec)
    monkeypatch.setattr(sim, "load_map", lambda _id: m)
    return World(Settings(map="essai", waves=0, **kw))


def _dist_to_path(x, y, pts) -> np.ndarray:
    best = np.full(len(x), np.inf)
    for (ax, ay), (bx, by) in zip(pts, pts[1:], strict=False):
        ux, uy = bx - ax, by - ay
        t = np.clip(((x - ax) * ux + (y - ay) * uy) / (ux * ux + uy * uy), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - t * ux, y - ay - t * uy))
    return best


def test_paths_are_parsed_and_validated():
    m = parse("t", SPEC)
    assert len(m.paths) == 1
    pts, width = m.paths[0]
    assert pts[0] == (4500.0, 300.0) and width == 200 and m.path_starts(0) == [0]
    assert parse("t", {k: v for k, v in SPEC.items() if k != "paths"}).paths == ()
    assert parse("t", {**SPEC, "paths": [{"points": [[4500, 300], [3000, 300]]}]}).paths[0][1] == 240  # défaut
    bad = [([{"points": [[4500, 300]]}], "2 à 64 points"), ([{"points": [[4500, 300], [9000, 300]]}], "hors du"),
           ([{"points": [[4500, 300], [4500, 300]]}], "confondus"),
           ([{"points": [[4500, 300], [3000, 300]], "width": 10}], "largeur"), ([[1, 2]], "attendu"),
           ("x", "liste")]
    for paths, words in bad:
        with pytest.raises(ValueError, match=words):
            parse("t", {**SPEC, "paths": paths})


def test_the_editor_warns_about_useless_or_blocked_paths():
    assert path_warnings(parse("t", SPEC)) == []
    far = {**SPEC, "paths": [{"points": [[3000, 2800], [3000, 2000]], "width": 200}]}
    w = path_warnings(parse("t", far))
    assert any("personne ne le prend" in x for x in w) and any("arrivée 0 : aucun chemin" in x for x in w)
    walled = {**SPEC, "obstacles": [[4400, 800, 200, 100]]}
    assert any("traverse un obstacle" in x for x in map_preview(parse("t", walled))["warnings"])
    assert path_warnings(load("grand-carrefour")) == []


def test_monsters_follow_their_corridor_and_spread_across_it(monkeypatch):
    w = _world(monkeypatch, monsters=150)
    assert w.paths_mode and w.segs.shape == (2, 9)
    for _ in range(int(15 * TICK_RATE)):
        w.step(1 / TICK_RATE)
    mons = np.flatnonzero(w.alive & (w.team == 1))
    ground = mons[sim.KIND_STATS[w.kind[mons], sim.FLY] == 0]
    on = ground[w.m_seg[ground] >= 0]
    assert len(on) > 50
    d = _dist_to_path(w.x[on], w.y[on], parse("t", SPEC).paths[0][0])
    assert np.percentile(d, 95) < 130                          # dans le couloir (± 100 px), à la foule près
    assert (w.m_seg[on] == 1).any()                            # certains ont pris le virage
    lane = w.m_lane[on]
    assert lane.min() < -0.3 and lane.max() > 0.3              # étalés sur la largeur
    # Sans chemin, ils seraient allés droit vers le QG (en diagonale) : ici ils longent x = 4500 avant le virage
    first = on[w.m_seg[on] == 0]
    assert np.abs(w.x[first] - 4500).max() < 140


def test_aggro_pulls_monsters_to_a_close_worker_but_not_to_a_far_one(monkeypatch):
    w = _world(monkeypatch, monsters=150)
    w.humans = {o: f"j{o}" for o in range(sim.OWNERS)}          # (une IA renverrait ses ouvriers à la récolte)
    near, far = w._new_worker(0), w._new_worker(0)
    assert w.order_workers(0, [near, far], "stop") == 2
    for u, d in ((near, 0), (far, 1)):
        w.x[u], w.y[u] = w.dep[d, 0], w.dep[d, 1]
    hp = float(w.hp[far])
    for _ in range(int(25 * TICK_RATE)):
        w.step(1 / TICK_RATE)
    assert near not in w.workers_of(0)                          # à 200 px du couloir : attrapé
    assert far in w.workers_of(0) and w.hp[far] == hp           # à 800 px : jamais vu par la horde


def test_a_map_with_paths_never_recomputes_the_flow_field(monkeypatch):
    w = _world(monkeypatch)

    def boom(*_a):
        raise AssertionError("carte de flux recalculée")
    monkeypatch.setattr(w, "_update_flow", boom)
    for _ in range(int(5 * TICK_RATE)):
        w.step(1 / TICK_RATE)
    assert w.flow_ms == 0.0
    plain = World(Settings(waves=0))
    assert not plain.paths_mode and plain.segs.shape == (0, 9)


def test_monsters_leave_the_path_at_its_end_and_head_for_the_hq(monkeypatch):
    w = _world(monkeypatch, monsters=60)
    for _ in range(int(40 * TICK_RATE)):
        w.step(1 / TICK_RATE)
    mons = np.flatnonzero(w.alive & (w.team == 1))
    left = mons[w.m_seg[mons] < 0]
    assert len(left) > 0
    # Ceux qui ont quitté le chemin sont passés le virage : à l'ouest de x = 4500 - 140
    assert (w.x[left] < 4500 - 140).mean() > 0.8 and math.isfinite(float(w.x[left].mean()))
