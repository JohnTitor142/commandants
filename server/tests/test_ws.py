"""Tests réseau : /health et flux WebSocket (hello JSON puis snapshots binaires)."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main, sim
from app.content.buildings import TOWER
from app.main import app, world
from app.sim import HEADER, NK


@pytest.fixture(autouse=True)
def free_seats():
    """Les sièges restent réservés après la déconnexion (seats.py) : on les libère entre deux tests."""
    yield
    for owner in main.seats.expire(float("inf")):
        world.release_commander(owner)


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
        assert hello["deposits"] and hello["worker"]["cost"] > 0 and hello["reg_time"] > 0
        assert ws.receive_json()["t"] == "players"
        assert ws.receive_json()["t"] == "buildings"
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
        (shop,) = [s for s in me["barracks"] if s[1] == 2]         # [bâtiment, type, file, recrues à sortir, bloquée]
        assert shop[2] == [2] or shop[3] > 0
        assert len(me["depot"]) == NK                             # un compteur par type d'unité (héros compris)


def test_a_building_site_is_seen_by_everyone():
    """Un joueur fait poser un chantier par son ouvrier : un spectateur le voit, puis voit son abandon."""
    with TestClient(app) as client, client.websocket_connect("/ws") as ws, client.websocket_connect("/ws") as other:
        ws.send_json({"t": "join", "name": "Bâtisseur"})
        owner = _next_json(ws, "you")["owner"]
        world.gold[owner] = 1000
        u = world._new_worker(owner)
        ring = [(world.bx + r * math.cos(a), world.by + r * math.sin(a)) for r in (420, 560, 680)
                for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
        x, y = next((round(p), round(q)) for p, q in ring if world.can_build(owner, TOWER, round(p), round(q)) is None)
        order = {"t": "construct", "b": TOWER, "x": x, "y": y}

        def sites(sock):
            return [s for s in _next_json(sock, "buildings")["b"] if s[1] == TOWER and s[2] == owner]
        ws.send_json(order)                                                 # sans ouvrier : ignoré
        ws.send_json({**order, "u": [65535]})                               # ouvrier inconnu : refusé
        assert "il faut un ouvrier" in _next_json(ws, "notice")["text"]
        assert not sites(ws)
        ws.send_json({**order, "u": [u]})
        while not (seen := sites(other)):
            pass
        assert seen[0][3:5] == [x, y] and seen[0][6] < 100                  # au bon endroit, en chantier
        ws.send_json({"t": "scrap", "b": seen[0][0]})
        while sites(other):
            pass
        world.hp[u] = -1.0                                                  # (le monde est partagé par les tests)


def test_refresh_resumes_the_same_commander():
    """Rafraîchir la page : on revient avec son jeton de siège et on retrouve son commandant."""
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"t": "join", "name": "Fidèle"})
            you = _next_json(ws, "you")
        owner, seat = you["owner"], you["seat"]
        assert owner is not None and seat
        assert world.players()[owner] == "Fidèle"                          # déconnecté mais réservé
        assert owner in main.seats.absent()
        with client.websocket_connect("/ws") as ws:                         # un autre joueur arrive entre-temps
            ws.send_json({"t": "join", "name": "Intrus"})
            assert _next_json(ws, "you")["owner"] != owner
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"t": "join", "name": "Fidèle", "seat": seat})
            again = _next_json(ws, "you")
            assert again == {"t": "you", "owner": owner, "seat": seat}
            assert owner not in _next_json(ws, "players")["away"]


def test_unknown_or_expired_seat_gets_a_new_commander():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"t": "join", "name": "Pressé", "seat": "jeton-inconnu"})
            you = _next_json(ws, "you")
        assert you["owner"] is not None and you["seat"] != "jeton-inconnu"
        assert main.seats.expire(float("inf")) == [you["owner"]]           # délai de grâce écoulé
        world.release_commander(you["owner"])
        assert world.players()[you["owner"]] is None                        # l'IA a repris le commandant
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"t": "join", "name": "Pressé", "seat": you["seat"]})
            assert _next_json(ws, "you")["seat"] != you["seat"]


def test_same_seat_in_a_second_tab_takes_over():
    """Le même siège ouvert deux fois : la nouvelle connexion le prend, l'ancienne est fermée sans le libérer."""
    with TestClient(app) as client, client.websocket_connect("/ws") as first:
        first.send_json({"t": "join", "name": "Double"})
        you = _next_json(first, "you")
        with client.websocket_connect("/ws") as second:
            second.send_json({"t": "join", "name": "Double", "seat": you["seat"]})
            assert _next_json(second, "you")["owner"] == you["owner"]
            closed = None
            for _ in range(400):                                        # l'ancienne connexion est fermée
                msg = first.receive()
                if msg["type"] == "websocket.close":
                    closed = msg["code"]
                    break
            assert closed == 4000
            assert you["owner"] not in main.seats.absent()             # le siège reste tenu par la nouvelle


def test_account_login_mid_game_keeps_the_commander(monkeypatch):
    """Un invité crée son compte en pleine partie : il garde son commandant, qui prend le pseudo du compte."""
    from app.accounts import Accounts
    monkeypatch.setattr(main, "accounts", Accounts(":memory:"))
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Commandant"})
        owner = _next_json(ws, "you")["owner"]
        token = client.post("/api/register", json={"name": "Clovis", "password": "soissons"}).json()["token"]
        ws.send_json({"t": "auth", "token": token})
        names = _next_json(ws, "players")["names"]
        while names[owner] != "Clovis":
            names = _next_json(ws, "players")["names"]
        assert main.account_of[owner] == main.accounts.account_for(token)
        ws.send_json({"t": "auth", "token": "jeton-faux"})                   # jeton faux : redevient invité
        _next_json(ws, "players")
        assert owner not in main.account_of


def test_leave_gives_the_commander_back_to_the_ai_at_once():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Pressé"})
        you = _next_json(ws, "you")
        ws.send_json({"t": "leave"})
        assert _next_json(ws, "you") == {"t": "you", "owner": None, "seat": None}
        assert world.players()[you["owner"]] is None and you["owner"] not in main.seats.absent()
        ws.send_json({"t": "join", "name": "Pressé", "seat": you["seat"]})   # son ancien jeton ne vaut plus rien
        assert _next_json(ws, "you")["seat"] != you["seat"]


def test_join_with_a_faction_then_switch_faction():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        ws.send_json({"t": "join", "name": "Nain", "faction": "nains"})
        owner = _next_json(ws, "you")["owner"]
        assert world.faction[owner] == "nains"
        assert _next_json(ws, "players")["factions"][owner] == "nains"
        world.gold[owner] = 1000
        ws.send_json({"t": "recruit", "kind": 0})                          # épéistes : pas chez les nains
        ws.send_json({"t": "faction", "faction": "gobelins"})               # faction inconnue : ignoré
        ws.send_json({"t": "faction", "faction": "nains"})                  # la même : rien ne change
        _next_json(ws, "players")                                           # (les messages sont traités dans l'ordre)
        assert world.gold[owner] == 1000 and world.faction[owner] == "nains"   # l'épéiste refusé n'a rien coûté
        ws.send_json({"t": "faction", "faction": "royaume"})                # partie pas commencée : relancée
        players = _next_json(ws, "players")
        assert players["factions"][owner] == "royaume"
        army = (world.reg_owner == owner) & ~world.reg_hero & (world.reg_state != sim.REG_EMPTY)
        assert set(world.reg_kind[army].tolist()) == set(sim.FACTIONS["royaume"]["start"])
        world.gold[owner] = 1000
        ws.send_json({"t": "recruit", "kind": 0})
        me = _next_json(ws, "me")
        while me["gold"] == 1000:
            me = _next_json(ws, "me")
        assert me["gold"] == 800
