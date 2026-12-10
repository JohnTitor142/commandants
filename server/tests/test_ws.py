"""Tests réseau : /health et flux WebSocket (hello JSON puis snapshots binaires)."""
from __future__ import annotations

import json

import numpy as np
from fastapi.testclient import TestClient

from app.main import app, world
from app.sim import HEADER


def test_health_reports_commit(monkeypatch):
    monkeypatch.setenv("SOURCE_COMMIT", "abc123")
    with TestClient(app) as client:
        r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["commit"] == "abc123"


def test_ws_sends_hello_then_keyframe_then_deltas():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["t"] == "hello"
        assert hello["w"] > 0 and hello["obstacles"]
        assert hello["deposits"] and hello["mine_cost"] > 0
        assert ws.receive_json()["t"] == "players"
        assert ws.receive_json()["t"] == "mines"
        game = ws.receive_json()
        assert game["t"] == "game" and game["hq"] > 0 and game["waves"] == 20 and game["events"] == []
        first = ws.receive_bytes()
        assert np.frombuffer(first, HEADER, 1)[0]["type"] == 1          # état complet d'abord
        second = ws.receive_bytes()
        assert np.frombuffer(second, HEADER, 1)[0]["type"] == 2         # puis les différences


def _next_json(ws, t: str) -> dict:
    """Lit les messages jusqu'au prochain message JSON de type `t` (les snapshots binaires s'intercalent)."""
    for _ in range(200):
        msg = ws.receive()
        if msg.get("text"):
            data = json.loads(msg["text"])
            if data["t"] == t:
                return data
    raise AssertionError(f"pas de message {t}")


def test_join_then_order_a_regiment():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Testeur"})
        owner = _next_json(ws, "you")["owner"]
        assert owner is not None
        assert _next_json(ws, "players")["names"][owner] == "Testeur"
        r = int(np.flatnonzero(world.reg_owner == owner)[0])
        ws.send_json({"t": "line", "regs": [r], "ax": "x"})                  # invalide : ignoré sans couper
        ws.send_json({"t": "line", "regs": [r], "ax": 900, "ay": 1000, "bx": 1100, "by": 1000})
        for _ in range(4):
            ws.receive()                                                     # laisse le serveur traiter
        assert world.reg_ty[r] == 1000
        assert world.reg_moving[r]


def test_recruit_spends_gold_and_player_state_is_private():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Recruteur"})
        owner = _next_json(ws, "you")["owner"]
        world.gold[owner] = 1000
        ws.send_json({"t": "recruit", "kind": 9})                          # invalide : ignoré
        ws.send_json({"t": "recruit", "kind": 2})                          # archers : 250
        me = _next_json(ws, "me")
        while me["gold"] != 750:
            me = _next_json(ws, "me")
        assert me["queue"] == [2] or me["mustering"][2] >= 0
        assert len(me["depot"]) == 4


def test_build_a_mine_is_seen_by_everyone():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Mineur"})
        owner = _next_json(ws, "you")["owner"]
        world.gold[owner] = 1000
        free = int(np.flatnonzero(world.mine_owner < 0)[0])
        ws.send_json({"t": "build", "dep": 99})                             # invalide : ignoré
        ws.send_json({"t": "build", "dep": free})
        mines = _next_json(ws, "mines")["mines"]
        while mines[free][0] != owner:
            mines = _next_json(ws, "mines")["mines"]
        assert mines[free][1] == 100                                        # PV en %
