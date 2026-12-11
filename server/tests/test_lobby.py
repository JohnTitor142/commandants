"""Salon (étape H1) : on attend les joueurs avant la partie ; départ quand tous sont prêts, ou au bout d'un délai."""
from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.sim import LOBBY_EMPTY, LOBBY_GO, LOBBY_MAX, PHASE_LOBBY, PHASE_PAUSE, TICK_RATE, Settings, World

DT = 1.0 / TICK_RATE


def run(w: World, seconds: float) -> None:
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def lobby_world() -> World:
    return World(Settings(monsters=0, lobby=True))


def test_nothing_moves_in_the_lobby():
    w = lobby_world()
    w.claim_commander("Anne")
    x0 = w.x.copy()
    w.order_line(0, [0], 900, 500, 1000, 500)                  # un ordre donné au salon attend le départ
    run(w, 5)
    assert w.phase == PHASE_LOBBY
    assert np.array_equal(w.x, x0)
    assert w.game_state()["phase"] == "lobby"


def test_starts_when_every_seated_player_is_ready():
    w = lobby_world()
    a, b = w.claim_commander("Anne"), w.claim_commander("Bruno")
    assert w.set_ready(a, True)
    run(w, LOBBY_GO + 1)
    assert w.phase == PHASE_LOBBY                               # Bruno n'est pas prêt
    w.set_ready(b, True)
    assert w.game_state()["ready"] == [a, b]
    run(w, LOBBY_GO - 0.5)
    assert w.phase == PHASE_LOBBY                               # compte à rebours
    w.set_ready(a, False)                                       # Anne se ravise : le compte à rebours repart
    run(w, 1)
    w.set_ready(a, True)
    run(w, LOBBY_GO - 0.5)
    assert w.phase == PHASE_LOBBY
    run(w, 1)
    assert w.phase == PHASE_PAUSE and w.ready == set()


def test_a_player_who_leaves_no_longer_blocks():
    w = lobby_world()
    a, b = w.claim_commander("Anne"), w.claim_commander("Bruno")
    w.set_ready(a, True)
    w.release_commander(b)
    run(w, LOBBY_GO + 0.5)
    assert w.phase == PHASE_PAUSE


def test_starts_anyway_after_the_maximum_wait():
    w = lobby_world()
    w.claim_commander("Absent")
    run(w, LOBBY_MAX - 1)
    assert w.phase == PHASE_LOBBY
    run(w, 1.5)
    assert w.phase == PHASE_PAUSE


def test_empty_lobby_starts_quickly_for_spectators():
    w = lobby_world()
    run(w, LOBBY_EMPTY - 1)
    assert w.phase == PHASE_LOBBY
    run(w, 1.5)
    assert w.phase == PHASE_PAUSE


def test_ready_is_refused_outside_the_lobby_and_for_ai_seats():
    w = lobby_world()
    assert not w.set_ready(2, True)                             # personne n'est assis là
    w2 = World(Settings(monsters=0))                            # sans salon : la partie démarre tout de suite
    a = w2.claim_commander("Anne")
    assert w2.phase == PHASE_PAUSE and not w2.set_ready(a, True)


def test_back_to_the_lobby_after_a_game():
    w = lobby_world()
    w.claim_commander("Anne")
    w.set_ready(0, True)
    run(w, LOBBY_GO + 0.5)
    w.base_hp = 0
    run(w, 1)
    assert w.phase == "lost"
    run(w, 25)                                                  # écran de fin, puis nouvelle partie
    assert w.phase == PHASE_LOBBY and w.humans == {0: "Anne"} and w.ready == set()


@pytest.fixture
def lobby_server(monkeypatch):
    w = lobby_world()
    monkeypatch.setattr(main, "world", w)
    yield w
    for owner in main.seats.expire(float("inf")):
        w.release_commander(owner)


def test_ws_ready_message(lobby_server):
    with TestClient(main.app) as client, client.websocket_connect("/ws") as ws:
        from tests.test_ws import _next_json
        assert _next_json(ws, "game")["phase"] == "lobby"
        ws.send_json({"t": "join", "name": "Anne"})
        owner = _next_json(ws, "you")["owner"]
        ws.send_json({"t": "ready", "ready": True})
        for _ in range(50):
            game = _next_json(ws, "game")
            if game["ready"] == [owner]:
                break
        assert game["ready"] == [owner] and game["go"] is not None
        ws.send_json({"t": "ready", "ready": "oui"})              # forme invalide : ignorée
        ws.send_json({"t": "leave"})
        assert _next_json(ws, "you")["owner"] is None
    assert lobby_server.ready == set()
