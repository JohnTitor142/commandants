"""Salons (plusieurs parties à la fois), don d'or et pings."""
from __future__ import annotations

import json
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.accounts import Limiter
from app.main import app, home, rooms
from app.rooms import EMPTY_TTL, HOME, PING_BURST, Room, Rooms
from app.sim import PHASE_LOBBY, Settings, World


@pytest.fixture(autouse=True)
def clean_rooms(monkeypatch):
    """Chaque test repart avec le seul salon public, sans siège réservé ni compteur d'essais."""
    monkeypatch.setattr(main, "rooms_by_ip", Limiter(10, 600))
    yield
    for owner in home.seats.expire(float("inf")):
        home.world.release_commander(owner)
    for code in [c for c in rooms.by_code if c != HOME]:
        rooms.remove(code)


def _next_json(ws, t: str) -> dict:
    for _ in range(300):
        msg = ws.receive()
        if msg.get("text"):
            data = json.loads(msg["text"])
            if data["t"] == t:
                return data
    raise AssertionError(f"pas de message {t}")


def _join(ws, name: str) -> int:
    ws.send_json({"t": "join", "name": name})
    return _next_json(ws, "you")["owner"]


def _world() -> World:
    return World(Settings(monsters=200))


# ------------------------------------------------------------------ registre (pur)
def test_registry_limits_and_codes():
    reg = Rooms(Room(HOME, _world()), max_rooms=3)
    a = reg.add(_world(), "A", True, 0.0)
    b = reg.add(_world(), "B", False, 0.0)
    assert a and b and a.code != b.code and len(a.code) == 5
    assert reg.full() and reg.add(_world(), "C", True, 0.0) is None
    assert reg.get(a.code.lower()) is a and reg.get(None) is reg.get("") and reg.get("ZZZZZ") is None
    assert [r.name for r in reg.listed()] == ["", "A"]          # le salon privé n'est pas listé
    reg.remove(HOME)
    assert reg.get("") is not None                               # le public ne se supprime pas


def test_empty_private_room_is_abandoned_after_a_while():
    room = Room("ABCDE", _world(), now=100.0)
    assert not room.abandoned(100.0 + EMPTY_TTL - 1)
    room.connections.add("ws")
    assert not room.abandoned(1000.0)
    room.connections.clear()
    assert not room.abandoned(1000.0 + EMPTY_TTL - 1) and room.abandoned(1000.0 + EMPTY_TTL)
    assert not Room(HOME, _world()).abandoned(1e9)


def test_two_worlds_do_not_share_state():
    """Une partie entrelacée avec une autre donne exactement la même chose que seule."""
    alone, mixed, other = _world(), _world(), World(Settings(monsters=200, seed=7, map="carrefour"))
    for _ in range(60):
        alone.step(0.05)
    for _ in range(60):
        mixed.step(0.05)
        other.step(0.05)
    for name in ("x", "y", "hp", "alive", "gold"):
        np.testing.assert_array_equal(getattr(alone, name), getattr(mixed, name), err_msg=name)


# ------------------------------------------------------------------ don d'or
def test_give_gold():
    w = _world()
    owner = w.claim_commander("Ana", None, None)
    w.gold[:] = 500
    other = (owner + 1) % 4
    assert w.give_gold(owner, other, 200)
    assert w.gold[owner] == 300 and w.gold[other] == 700
    assert not w.give_gold(owner, other, 301)                    # pas assez d'or
    assert not w.give_gold(owner, owner, 10)
    assert not w.give_gold(owner, 4, 10)
    assert not w.give_gold(owner, other, -5)
    assert not w.give_gold(other, owner, 10)                     # une IA ne donne pas
    w.phase = PHASE_LOBBY
    assert not w.give_gold(owner, other, 10)
    assert w.gold[owner] == 300 and w.gold.sum() == 2000


# ------------------------------------------------------------------ réseau
def test_unknown_room_is_refused():
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as e, client.websocket_connect("/ws?room=NOPE1") as ws:
            ws.receive_json()
        assert e.value.code == 4004


def test_private_room_is_a_separate_game():
    with TestClient(app) as client:
        code = client.post("/api/rooms", json={"name": " Entre  amis "}).json()["code"]
        assert [r["code"] for r in client.get("/api/rooms").json()["rooms"]] == [""]     # privé : pas listé
        with client.websocket_connect("/ws") as public, client.websocket_connect(f"/ws?room={code}") as private:
            a, b = _join(public, "Ana"), _join(private, "Bob")
            assert a == b                                        # chaque salon a ses 4 commandants
            assert home.world.players()[a] == "Ana"
            assert rooms.get(code).world.players()[b] == "Bob"
            assert rooms.get(code).world is not home.world
        assert client.get("/health").json()["rooms"] == 2


def test_public_room_is_listed():
    with TestClient(app) as client:
        code = client.post("/api/rooms", json={"name": "Ouvert", "public": True}).json()["code"]
        listed = client.get("/api/rooms").json()["rooms"]
        assert [(r["code"], r["name"], r["players"]) for r in listed][1] == (code, "Ouvert", 0)


def test_room_limit():
    with TestClient(app) as client:
        for _ in range(rooms.max_rooms - 1):
            assert client.post("/api/rooms", json={}).status_code == 200
        assert client.get("/api/rooms").json()["full"]
        assert client.post("/api/rooms", json={}).status_code == 503


def test_abandoned_room_disappears():
    with TestClient(app) as client:
        code = client.post("/api/rooms", json={}).json()["code"]
        rooms.get(code).empty_since = time.monotonic() - EMPTY_TTL
        for _ in range(50):
            if rooms.get(code) is None:
                break
            time.sleep(0.05)
        assert rooms.get(code) is None and code not in main.loops


def test_guest_without_a_name_takes_the_colour_name():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        owner = _join(ws, "Commandant")
        assert _next_json(ws, "players")["names"][owner] == main.OWNER_NAMES[owner]


def test_gift_and_ping_over_the_network():
    with TestClient(app) as client:
        code = client.post("/api/rooms", json={}).json()["code"]
        url = f"/ws?room={code}"
        with client.websocket_connect(url) as ana, client.websocket_connect(url) as bob, \
                client.websocket_connect("/ws") as outsider:
            a, b = _join(ana, "Ana"), _join(bob, "Bob")
            world = rooms.get(code).world
            world.gold[:] = 1000
            ana.send_json({"t": "give", "to": b, "amount": 250})
            while (me := _next_json(bob, "me"))["gold"] != 1250:
                pass
            assert me["gold"] == 1250 and world.gold[a] == 750

            outsider.send_json({"t": "ping", "x": 100, "y": 100})          # spectateur : ignoré
            for _ in range(PING_BURST + 3):                                # trop de pings : les suivants sont jetés
                ana.send_json({"t": "ping", "x": 100, "y": 200, "kind": "help"})
            ana.send_json({"t": "ping", "x": 99999, "y": 0})               # hors carte : ignoré
            assert _next_json(bob, "ping") == {"t": "ping", "owner": a, "x": 100, "y": 200, "kind": "help"}
            bob.send_json({"t": "ping", "x": 5, "y": 6})
            seen = [_next_json(ana, "ping") for _ in range(PING_BURST + 1)]
            assert [p["owner"] for p in seen] == [a] * PING_BURST + [b]


# ------------------------------------------------------------------ menu : choisir sa couleur, en changer, fiches
def _lobby() -> World:
    return World(Settings(monsters=200, lobby=True, factions=("royaume", "nains", "elfes", "moderne")))


def test_claim_a_chosen_colour_or_nothing():
    w = _lobby()
    assert w.claim_commander("Ana", "orcs", "taiko", want=2) == 2
    assert w.faction[2] == "orcs" and w.hero_pick[2] == "taiko" and w.faction[0] == "royaume"
    assert w.claim_commander("Bob", "orcs", None, want=2) is None        # prise : pas une autre couleur à la place
    assert w.claim_commander("Bob") == 0


def test_move_to_another_colour_keeps_my_picks():
    w = _lobby()
    w.claim_commander("Ana", "orcs", "taiko", want=2)
    w.claim_commander("Bob", want=3)
    assert not w.move_commander(2, 3) and not w.move_commander(2, 2) and not w.move_commander(0, 1)
    assert w.move_commander(2, 1)
    assert w.players() == [None, "Ana", None, "Bob"]
    assert w.faction[1] == "orcs" and w.hero_pick[1] == "taiko"
    assert w.faction[2] == "nains" and w.hero_pick[2] == "socle"         # l'IA garde la faction de la place d'avant
    assert w.start_game(1) and not w.move_commander(1, 0)                # partie lancée : on ne bouge plus


def test_change_colour_over_the_websocket():
    room = rooms.add(_lobby(), "Test", False, time.monotonic())
    url = f"/ws?room={room.code}"
    with TestClient(app) as client, client.websocket_connect(url) as ws:
        ws.send_json({"t": "join", "name": "Commandant", "faction": "nains", "owner": 3})
        you = _next_json(ws, "you")
        assert you["owner"] == 3 and _next_json(ws, "players")["names"][3] == "Jaune"
        ws.send_json({"t": "seat", "owner": 1})
        moved = _next_json(ws, "you")
        assert moved["owner"] == 1 and moved["seat"] == you["seat"]
        who = _next_json(ws, "players")
        assert who["names"] == [None, "Rouge", None, None] and who["factions"][1] == "nains"
        assert room.seats.resume(you["seat"]) == 1                       # une coupure rend la nouvelle place
        with client.websocket_connect(url) as other:                   # la place prise est refusée
            other.send_json({"t": "join", "name": "Bob", "owner": 1})
            assert _next_json(other, "you")["owner"] is None
        ws.send_json({"t": "leave"})
        assert _next_json(ws, "you")["owner"] is None


def test_menu_sheets_and_map_view():
    info = _lobby().static_info()
    for roster in info["factions"].values():
        assert all(info["troops"][k]["hp"] > 0 for k in roster)
    assert info["troops"][4] is None                                     # un monstre a sa fiche au bestiaire
    for h in info["heroes"]:
        assert len(h["kit"]) == len(h["spells"]) and h["stats"]["hp"][0] > 0
    with TestClient(app) as client:
        v = client.get("/api/maps/grand-carrefour/view").json()
        assert len(v["seats"]) == 4 and v["spawns"] and v["w"] == 9600
        assert all(0 < x < v["w"] and 0 < y < v["h"] for x, y in v["seats"])
        assert client.get("/api/maps/nexiste-pas/view").status_code == 404
        room = client.get("/api/rooms").json()["rooms"][0]
        assert room["map_id"] and len(room["names"]) == 4
