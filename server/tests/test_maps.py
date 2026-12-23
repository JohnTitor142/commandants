"""Cartes en données (app/maps/*.json, content/maps.py) : chaque fichier est valide, la classique garde ses valeurs,
le Carrefour met un commandant de chaque côté du QG et la horde arrive des 4 côtés ; changement de carte au salon."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app.content.maps import CLASSIC, available, catalog, load, parse, path_for, reachable, validate
from app.models import client_msg
from app.sim import (
    BARRACKS_R,
    BASE_X,
    BASE_Y,
    DEPOSITS,
    HALL_SPOTS,
    OBSTACLES,
    PHASE_LOBBY,
    PHASE_PAUSE,
    TICK_RATE,
    Settings,
    World,
    _barracks,
    hero_spawn,
    map_preview,
)


def test_every_map_file_is_valid():
    # 17/12 : Grand carrefour = carte par défaut ; la classique ne sert plus qu'aux tests (jamais proposée)
    assert available()[0] == "grand-carrefour" and "carrefour" in available() and "classique" not in available()
    for m in available():
        assert validate(load(m)) == [], m
    assert [c["id"] for c in catalog()] == available()
    assert all(c["builtin"] for c in catalog())                    # cartes du dépôt (pas envoyées)
    assert load("classique").id == "classique"                    # toujours chargeable (tests, MAP=classique)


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
    a0 = (0.5 / (4 * HALL_SPOTS) - 0.5) * 2.3        # 2 casernes par commandant (halls.py)
    assert (bx, by) == pytest.approx((480 + BARRACKS_R * math.cos(a0), 1600 + BARRACKS_R * math.sin(a0) * 1.3))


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
    assert w.phase == PHASE_LOBBY and w.map.id == "classique"
    assert not w.set_map(3, "carrefour")                          # pas assis
    assert not w.set_map(o, "nulle-part")
    assert w.set_map(o, "carrefour")
    assert w.map.id == "carrefour" and w.bx == 2400 and w.phase == PHASE_LOBBY
    assert w.humans == {o: "Alice"} and w.faction[o] == "nains"
    assert w.static_info()["map"]["id"] == "carrefour" and w.game_state()["map"] == "carrefour"
    assert {m["id"] for m in w.static_info()["maps"]} >= {"grand-carrefour", "carrefour"}
    w.restart()
    assert w.map.id == "carrefour"                                # la partie suivante reste sur cette carte
    w.phase = PHASE_PAUSE
    assert not w.set_map(o, "classique")                          # plus pendant la partie


def test_map_message_is_validated():
    assert client_msg.validate_python({"t": "map", "map": "carrefour"}).map == "carrefour"
    for bad in ("", "../x", "A B", "x" * 40):
        with pytest.raises(ValueError):
            client_msg.validate_python({"t": "map", "map": bad})


def test_preview_places_each_commander_and_warns_about_blocked_paths():
    good = json.loads(path_for("carrefour").read_text(encoding="utf-8"))
    p = map_preview(load("carrefour"))
    assert p["warnings"] == []
    lines = [q for q in p["places"] if q["kind"] == "ligne"]
    assert len(lines) == 24 and {q["owner"] for q in lines} == {0, 1, 2, 3}
    north = [q for q in lines if q["owner"] == 0]
    assert all(q["y"] < 1600 for q in north)                      # Bleu au nord du QG
    assert reachable(load("carrefour")) == [True] * 4
    walled = parse("t", {**good, "obstacles": [*good["obstacles"], [800, 200, 3200, 80]]})  # arrivée nord murée
    assert reachable(walled)[0] is False
    assert any("aucun chemin" in w for w in map_preview(walled)["warnings"])


def test_editor_api_checks_lists_and_saves_only_when_allowed(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import main
    from app.content import maps
    good = json.loads(path_for("carrefour").read_text(encoding="utf-8"))
    with TestClient(main.app) as client:
        assert {m["id"] for m in client.get("/api/maps").json()["maps"]} >= {"grand-carrefour", "carrefour"}
        assert client.get("/api/maps/carrefour").json()["base"] == [2400, 1600]
        assert client.get("/api/maps/inconnue").status_code == 404
        assert client.get("/api/maps/A..B").status_code == 400
        r = client.post("/api/maps/check", json=good).json()
        assert r["ok"] and len(r["places"]) == 4 * 6 + 4 + 4 * HALL_SPOTS
        r = client.post("/api/maps/check", json={**good, "base": [100, 100]}).json()
        assert not r["ok"] and any("QG" in e for e in r["errors"])
        assert not client.post("/api/maps/check", json={**good, "sectors": 3}).json()["ok"]
        monkeypatch.delenv("MAP_EDITOR_SAVE", raising=False)
        assert client.put("/api/maps/essai", json=good).status_code == 401      # il faut un compte
        monkeypatch.setenv("MAP_EDITOR_SAVE", "1")
        monkeypatch.setattr(maps, "MAPS_DIR", tmp_path)
        assert client.put("/api/maps/classique", json=good).status_code == 400
        assert client.put("/api/maps/essai", json={**good, "base": [1, 1]}).status_code == 400
        assert client.put("/api/maps/essai", json=good).json()["ok"]
        assert json.loads((tmp_path / "essai.json").read_text(encoding="utf-8"))["base"] == [2400, 1600]


def test_map_size_is_validated_and_sizes_the_world():
    good = json.loads(path_for("carrefour").read_text(encoding="utf-8"))
    for size in ([4000, 3205], [2000, 3200], [16160, 3200], [4800], "grand"):
        with pytest.raises(ValueError, match="size"):
            parse("t", {**good, "size": size})
    assert parse("t", good).size == (4800, 3200)                  # champ absent : taille habituelle
    w = World(Settings(map="grand-carrefour", waves=0))
    assert (w.w, w.h, w.cols, w.rows) == (9600, 6400, 300, 200)
    assert w.pos_scale == 6 and w.static_info()["pos_scale"] == 6     # 9 600 x 6 < 65 536
    assert w.static_info()["w"] == 9600 and len(w.static_info()["paths"]) == 4
    assert World(Settings(waves=0)).pos_scale == 8


def test_a_big_map_streams_positions_at_its_own_scale():
    from tests.test_sim import Client
    w = World(Settings(map="grand-carrefour", waves=0, monsters=300))
    c = Client()
    c.apply(w.snapshot(want_key=True)[1])
    for _ in range(int(20 * TICK_RATE)):
        w.step(1 / TICK_RATE)
        c.apply(w.snapshot()[0])
    live = np.flatnonzero(w.alive)
    assert len(live) > 300 and (w.x[live] > 4800).any()           # des unités au-delà de l'ancienne limite
    assert np.array_equal(c.x[live], w.known_x[live]) and np.array_equal(c.y[live], w.known_y[live])
    assert np.abs(c.x[live] / w.pos_scale - w.x[live]).max() < 1.0  # en 1/6 de px : à moins d'un pixel
    assert np.abs(c.y[live] / w.pos_scale - w.y[live]).max() < 1.0


def test_a_logged_in_player_uploads_a_map_without_redeploy(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import main
    monkeypatch.delenv("MAP_EDITOR_SAVE", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    good = json.loads(path_for("carrefour").read_text(encoding="utf-8"))
    with TestClient(main.app) as client:
        def account(name):
            r = client.post("/api/register", json={"name": name, "password": "motdepasse-solide"}).json()
            return {"Authorization": f"Bearer {r['token']}"}
        alice, bob = account("alice-maps"), account("bob-maps")
        assert client.put("/api/maps/ma-carte", json=good).status_code == 401
        assert client.put("/api/maps/ma-carte", json={**good, "base": [1, 1]}, headers=alice).status_code == 400
        assert client.put("/api/maps/carrefour", json=good, headers=alice).status_code == 400   # carte du jeu
        assert client.put("/api/maps/ma-carte", json=good, headers=alice).json()["ok"]
        assert (tmp_path / "maps" / "ma-carte.json").is_file()
        mine = {m["id"]: m for m in client.get("/api/maps").json()["maps"]}["ma-carte"]
        assert not mine["builtin"]                                               # carte envoyée
        assert client.get("/api/maps/ma-carte").json()["base"] == good["base"]
        assert load("ma-carte").id == "ma-carte"                                # jouable par le salon
        assert client.put("/api/maps/ma-carte", json=good, headers=bob).status_code == 400      # pas la sienne
        assert client.put("/api/maps/ma-carte", json=good, headers=alice).json()["ok"]         # mise à jour
        assert client.delete("/api/maps/ma-carte", headers=bob).status_code == 400
        assert client.delete("/api/maps/ma-carte", headers=alice).json()["ok"]
        assert client.get("/api/maps/ma-carte").status_code == 404


def test_hidden_maps_leave_the_lobby_but_stay_loadable(monkeypatch):
    from app.content.maps import catalog
    monkeypatch.setenv("HIDDEN_MAPS", "carrefour")
    assert "carrefour" not in {m["id"] for m in catalog()}
    assert load("carrefour").id == "carrefour"
