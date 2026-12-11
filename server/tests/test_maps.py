"""Cartes en données (app/maps/*.json, content/maps.py) : chaque fichier est valide, la classique garde ses valeurs,
le Carrefour met un commandant de chaque côté du QG et la horde arrive des 4 côtés ; changement de carte au salon."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.content.maps import CLASSIC, available, catalog, load, parse, validate
from app.models import client_msg
from app.sim import (
    BASE_X,
    BASE_Y,
    DEPOSITS,
    OBSTACLES,
    PHASE_LOBBY,
    PHASE_PAUSE,
    TICK_RATE,
    Settings,
    World,
    _barracks,
    hero_spawn,
)


def test_every_map_file_is_valid():
    assert available()[0] == "classique" and "carrefour" in available()
    for m in available():
        assert validate(load(m)) == [], m
    assert [c["id"] for c in catalog()] == available()


def test_the_classic_map_keeps_its_historic_values():
    assert (BASE_X, BASE_Y) == (480.0, 1600.0)
    assert OBSTACLES[0] == [2000, 300, 260, 900] and len(OBSTACLES) == 6
    assert DEPOSITS[-1] == (1750.0, 2300.0, 5.0)
    assert CLASSIC.arc == pytest.approx(2.3) and CLASSIC.facing == 0
    x, y, face = hero_spawn(0)                                   # même formule qu'avant (arc vers l'est, aplati)
    ang = (0.5 / 4 - 0.5) * 2.3
    ox, oy = math.cos(ang), math.sin(ang) * 1.3
    n = math.hypot(ox, oy)
    assert (x, y) == pytest.approx((480 + 230 * ox / n, 1600 + 230 * oy / n))
    bx, by, _, _ = _barracks()[0]
    a0 = (0.5 / 20 - 0.5) * 2.3
    assert (bx, by) == pytest.approx((480 + 290 * math.cos(a0), 1600 + 290 * math.sin(a0) * 1.3))


def test_crossroads_puts_one_commander_on_each_side():
    w = World(Settings(map="carrefour"))
    bx, by = w.bx, w.by
    assert (bx, by) == (2400, 1600)
    sides = []
    for o in range(4):
        regs = [r for r in range(24) if w.reg_owner[r] == o]                 # sa ligne de départ
        mx, my = np.mean(w.reg_cx[regs]), np.mean(w.reg_cy[regs])
        sides.append(round(math.degrees(math.atan2(my - by, mx - bx))) % 360)
    assert sides == [270, 0, 90, 180]                            # nord, est, sud, ouest
    for o in range(4):
        hx, hy, _ = hero_spawn(o, w.map)
        assert math.hypot(hx - bx, hy - by) == pytest.approx(230)


def test_crossroads_horde_comes_from_all_four_sides():
    w = World(Settings(map="carrefour", monsters=400, waves=0))
    seen = set()
    for _ in range(40):
        w._spawn_monsters(20)
    mons = np.flatnonzero(w.alive & (w.team == 1))
    for x, y in zip(w.x[mons], w.y[mons], strict=True):
        seen.add("N" if y < 400 else "S" if y > 2800 else "W" if x < 1300 else "E" if x > 3500 else "?")
    assert seen == {"N", "S", "E", "W"}
    assert not w.blocked[(w.x[mons] // 32).astype(int), (w.y[mons] // 32).astype(int)].any()


def test_a_crossroads_game_runs_and_monsters_reach_the_lines():
    w = World(Settings(map="carrefour", waves=20, seed=3))
    for _ in range(int(80 * TICK_RATE)):
        w.step(1 / TICK_RATE)
    assert w.kills > 50 and w.base_hp > 0


def test_validation_catches_design_mistakes():
    good = {"base": [2400, 1600], "spawns": [[4500, 1600, 40, 200]], "deposits": [[1000, 1000, 2]],
            "obstacles": [[3000, 100, 100, 100]], "sectors": {"facing": 0, "arc": 120}}
    assert validate(parse("t", good)) == []
    bad = [({"base": [100, 1600]}, "QG"), ({"spawns": []}, "arrivée"), ({"spawns": [[3050, 150, 0, 0]]}, "obstacle"),
           ({"spawns": [[2900, 1600, 0, 0]]}, "1 000 px"), ({"obstacles": [[2300, 1500, 100, 100]]}, "QG"),
           ({"deposits": [[3050, 150, 2]]}, "gisement"), ({"sectors": {"arc": 400}}, "arc")]
    for change, words in bad:
        with pytest.raises(ValueError, match=words):
            parse("t", {**good, **change})
    with pytest.raises(ValueError):
        load("../secret")
    with pytest.raises(ValueError):
        World(Settings(map="inconnue"))


def test_a_seated_player_switches_map_in_the_lobby():
    w = World(Settings(lobby=True))
    o = w.claim_commander("Alice", "nains")
    w.set_ready(o, True)
    assert w.phase == PHASE_LOBBY and w.map.id == "classique"
    assert not w.set_map(3, "carrefour")                          # pas assis
    assert not w.set_map(o, "nulle-part")
    assert w.set_map(o, "carrefour")
    assert w.map.id == "carrefour" and w.bx == 2400 and w.phase == PHASE_LOBBY
    assert w.humans == {o: "Alice"} and w.faction[o] == "nains" and not w.ready
    assert w.static_info()["map"]["id"] == "carrefour" and w.game_state()["map"] == "carrefour"
    assert {m["id"] for m in w.static_info()["maps"]} >= {"classique", "carrefour"}
    w.restart()
    assert w.map.id == "carrefour"                                # la partie suivante reste sur cette carte
    w.phase = PHASE_PAUSE
    assert not w.set_map(o, "classique")                          # plus pendant la partie


def test_map_message_is_validated():
    assert client_msg.validate_python({"t": "map", "map": "carrefour"}).map == "carrefour"
    for bad in ("", "../x", "A B", "x" * 40):
        with pytest.raises(ValueError):
            client_msg.validate_python({"t": "map", "map": bad})
