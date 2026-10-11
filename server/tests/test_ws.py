"""Bout en bout : WebSocket, protocole, validation des messages."""
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import main
from app.game import BUILDINGS, PROTOCOL_VERSION, UNITS, Settings, World
from app.models import client_msg


def recv_until(ws, pred, limit=400):
    for _ in range(limit):
        msg = json.loads(ws.receive_text())
        if pred(msg):
            return msg
    raise AssertionError("message attendu jamais reçu")


def fresh_client(**kw):
    main.world = World(Settings(**{"fill_to": 0, **kw}), seed=7)
    main.connections.clear()
    return TestClient(main.app)


def join(ws, name):
    ws.send_text(json.dumps({"t": "join", "name": name}))
    return json.loads(ws.receive_text())


def test_health(monkeypatch):
    monkeypatch.setenv("SOURCE_COMMIT", "abc123")
    with fresh_client() as c:
        h = c.get("/health").json()
        assert h["ok"] is True and h["commit"] == "abc123"


def test_welcome_contains_map_kinds_and_state():
    with fresh_client(fill_to=6) as c, c.websocket_connect("/ws") as ws:
        w = join(ws, "Alice")
        assert w["t"] == "welcome" and w["v"] == PROTOCOL_VERSION and w["team"] == 0
        assert w["map"]["w"] == 4800 and len(w["map"]["blockers"]) >= 8
        assert set(w["units"]) == set(UNITS)
        assert w["buildings"]["barracks"]["trains"] == ["militia", "spearman", "manatarms"]
        assert w["units"]["spearman"]["bonus"] == [["cav", 3.0]] and w["units"]["monk"]["heal"] > 0
        assert set(w["buildings"]) == set(BUILDINGS)
        assert len(w["cmd"]) == 6 and sum(1 for r in w["cmd"] if r[4] == 0) == 1   # 1 humain + 5 IA
        assert [b[1] for b in w["full"]["b"]].count("hq") == 2
        s = recv_until(ws, lambda m: m["t"] == "s")
        assert s["ph"] == "play" and s["me"]["gold"] >= 200 and s["me"]["cap"] == 40


def test_two_humans_build_train_and_move_through_the_socket():
    with fresh_client() as c, c.websocket_connect("/ws") as a, c.websocket_connect("/ws") as b:
        wa = join(a, "Bleu")
        join(b, "Rouge")
        world = main.world
        hq = world.hq(0)
        world.commanders[wa["id"]].gold = 1000
        a.send_text(json.dumps({"t": "build", "kind": "barracks", "x": hq.x, "y": hq.y - 250}))
        s = recv_until(a, lambda m: m["t"] == "s" and any(r[1] == "barracks" for r in m.get("b", [])))
        bid = next(r[0] for r in s["b"] if r[1] == "barracks")
        bld = world.buildings[bid]
        bld.built = 1.0
        a.send_text(json.dumps({"t": "train", "building": bid, "kind": "spearman"}))
        a.send_text(json.dumps({"t": "rally", "building": bid, "x": 900, "y": 1200}))
        s = recv_until(a, lambda m: m["t"] == "s" and any(q[0] == bid and q[2] for q in m["me"]["q"]))
        bld.progress = 100                       # on accélère la production
        s = recv_until(a, lambda m: m["t"] == "s" and m.get("nu"))
        uid = s["nu"][0][0]
        a.send_text(json.dumps({"t": "move", "ids": [uid], "x": 1500, "y": 1300}))
        recv_until(a, lambda m: m["t"] == "s" and "u" in m)   # elle bouge (écarts de position)
        assert world.units[uid].dest is not None


def test_refused_build_sends_the_reason():
    with fresh_client() as c, c.websocket_connect("/ws") as a, c.websocket_connect("/ws") as b:
        join(a, "Bleu")
        join(b, "Rouge")
        a.send_text(json.dumps({"t": "build", "kind": "tower", "x": 2400, "y": 1400}))
        err = recv_until(a, lambda m: m["t"] == "err")
        assert err["m"] == "trop loin de votre camp"


def test_cannot_command_enemy_units():
    with fresh_client() as c, c.websocket_connect("/ws") as a, c.websocket_connect("/ws") as b:
        join(a, "Bleu")
        wb = join(b, "Rouge")
        u = main.world._add_unit(main.world.commanders[wb["id"]], "archer", 3000, 1250)
        a.send_text(json.dumps({"t": "move", "ids": [u.id], "x": 100, "y": 100}))
        recv_until(a, lambda m: m["t"] == "s")
        assert u.mode == "idle"


def test_garbage_is_ignored_and_flooding_is_cut():
    with fresh_client() as c, c.websocket_connect("/ws") as ws:
        ws.send_text("pas du json")
        ws.send_text(json.dumps({"t": "move", "ids": [1], "x": "nan", "y": 0}))
        assert join(ws, "A")["t"] == "welcome"
        for _ in range(80):
            ws.send_text(json.dumps({"t": "stop", "ids": [1]}))
        with pytest.raises(Exception):  # noqa: B017 - fermeture 1008 (débit), le type d'exception dépend de Starlette
            recv_until(ws, lambda m: False, limit=1000)


def test_disconnect_hands_the_army_to_an_ai():
    with fresh_client(fill_to=6) as c:
        with c.websocket_connect("/ws") as a:
            cid = join(a, "Alice")["id"]
            with c.websocket_connect("/ws") as b:
                join(b, "Bob")
            recv_until(a, lambda m: m["t"] == "s" and "cmd" in m)
            assert main.world.commanders[cid].human
        assert main.world.real_count == 0


@pytest.mark.parametrize("msg", [
    {"t": "move", "ids": [], "x": 1, "y": 1},                       # aucune unité
    {"t": "move", "ids": list(range(1, 300)), "x": 1, "y": 1},      # trop d'unités
    {"t": "move", "ids": [1], "x": 1e9, "y": 1},                    # hors limites
    {"t": "build", "kind": "hq", "x": 1, "y": 1},                   # pas constructible
    {"t": "train", "building": 1, "kind": "infantry"},              # ancien type (protocole 1)
    {"t": "train", "building": 1, "kind": "dragon"},
    {"t": "attack", "ids": [1], "target": -5},
    {"t": "join", "name": "x" * 100},
    {"t": "explode"},
])
def test_invalid_messages_are_rejected(msg):
    with pytest.raises(ValidationError):
        client_msg.validate_python(msg)


def test_valid_messages_are_accepted():
    for m in [{"t": "move", "ids": [1, 2], "x": 10.5, "y": 20, "am": True},
              {"t": "attack", "ids": [3], "target": 9}, {"t": "stop", "ids": [3]},
              {"t": "build", "kind": "tower", "x": 500, "y": 600},
              {"t": "build", "kind": "wall", "x": 500, "y": 600}, {"t": "train", "building": 4, "kind": "monk"},
              {"t": "train", "building": 4, "kind": "cavalry"},
              {"t": "rally", "building": 4, "x": 1, "y": 2}, {"t": "join", "name": "Zoé"}]:
        assert client_msg.validate_python(m).t == m["t"]
