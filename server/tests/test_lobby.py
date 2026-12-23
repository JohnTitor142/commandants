"""Session de jeu : le salon attend sans minuterie ; un joueur assis lance, arrête ou relance la partie ; faction,
héros et carte ne se choisissent qu'au salon."""
from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.sim import EMPTY_RESET, PHASE_LOBBY, PHASE_PAUSE, PHASE_WAVE, TICK_RATE, Settings, World

DT = 1.0 / TICK_RATE


def run(w: World, seconds: float) -> None:
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def lobby_world() -> World:
    return World(Settings(monsters=0, lobby=True))


def test_regiments_are_counted_in_the_lobby():
    """Au salon aucun pas n'est simulé : les effectifs sont comptés dès la création (sinon le client ne dessine ni
    emprise ni drapeau avant le départ)."""
    w = lobby_world()
    start = np.arange(4 * 6)
    assert (w.reg_alive[start] == w.reg_cap[start]).all()
    assert (w.reg_alive[w.hero_reg] == 1).all()


def test_nothing_moves_in_the_lobby_and_it_never_starts_by_itself():
    w = lobby_world()
    w.claim_commander("Anne")
    x0 = w.x.copy()
    w.order_line(0, [0], 900, 500, 1000, 500)                  # un ordre donné au salon attend le départ
    run(w, 200)                                                 # bien plus que l'ancienne minuterie de 90 s
    assert w.phase == PHASE_LOBBY
    assert np.array_equal(w.x, x0)
    assert w.game_state()["phase"] == "lobby"


def test_an_empty_lobby_waits_too():
    w = lobby_world()
    run(w, 100)
    assert w.phase == PHASE_LOBBY


def test_a_seated_player_starts_the_game():
    w = lobby_world()
    a = w.claim_commander("Anne")
    assert not w.start_game(2)                                  # personne n'est assis là
    assert w.start_game(a)
    assert w.phase == PHASE_PAUSE
    assert not w.start_game(a)                                  # déjà lancée
    run(w, 25)
    assert w.phase == PHASE_WAVE and w.wave == 1


def test_stop_returns_to_the_lobby_and_keeps_players_faction_and_hero():
    w = lobby_world()
    a = w.claim_commander("Anne", "nains", "taiko")
    w.start_game(a)
    run(w, 25)
    assert w.phase == PHASE_WAVE
    assert w.stop_game(a)
    assert w.phase == PHASE_LOBBY and w.wave == 0 and w.humans == {a: "Anne"}
    assert w.faction[a] == "nains" and w.hero_pick[a] == "taiko" and w.heroes[a].defn.id == "taiko"
    assert not w.stop_game(a)                                   # déjà au salon


def test_restart_starts_a_fresh_game_at_once():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    run(w, 25)
    w.gold[a] = 5
    assert w.restart_game(a)
    assert w.phase == PHASE_PAUSE and w.wave == 0 and w.gold[a] == 300
    assert not lobby_world().restart_game(0)                    # rien à relancer au salon


def test_only_a_seated_player_controls_the_session():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    assert not w.stop_game(1) and not w.restart_game(1)         # le commandant 1 est une IA
    assert w.phase == PHASE_PAUSE


def test_the_end_screen_waits_for_a_choice():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    w.base_hp = 0
    run(w, 1)
    assert w.phase == "lost"
    run(w, 120)                                                 # plus de nouvelle partie automatique
    assert w.phase == "lost"
    assert w.restart_game(a) and w.phase == PHASE_PAUSE
    w.base_hp = 0
    run(w, 1)
    assert w.stop_game(a) and w.phase == PHASE_LOBBY and w.humans == {a: "Anne"}


def test_without_a_lobby_the_end_screen_restarts_by_itself():
    w = World(Settings(monsters=0))
    w.base_hp = 0
    run(w, 1)
    assert w.phase == "lost"
    run(w, 25)
    assert w.phase == PHASE_PAUSE and w.games == 1


def test_faction_hero_and_map_are_locked_once_the_game_runs():
    w = lobby_world()
    a = w.claim_commander("Anne")
    assert w.set_faction(a, "nains") and w.set_hero(a, "taiko")
    w.start_game(a)
    assert not w.set_faction(a, "royaume") and not w.set_hero(a, "gambler") and not w.set_map(a, "carrefour")
    assert w.faction[a] == "nains" and w.hero_pick[a] == "taiko"
    run(w, 25)                                                  # ni en vague
    assert not w.set_hero(a, "socle")
    w.stop_game(a)
    assert w.set_hero(a, "gambler") and w.heroes[a].defn.id == "gambler"     # de nouveau possible au salon


def _army_kinds(w: World, owner: int) -> set[int]:
    """Types des régiments (héros exclu) de ce commandant et de leurs soldats vivants."""
    from app.sim import REG_EMPTY
    regs = np.flatnonzero((w.reg_owner == owner) & (w.reg_state != REG_EMPTY) & ~w.reg_hero)
    units = np.flatnonzero(w.alive & (w.team == 0) & np.isin(w.reg, regs))
    return set(w.reg_kind[regs].tolist()) | set(w.kind[units].tolist())


@pytest.mark.parametrize("faction", ["orcs", "elfes", "steppes"])
def test_a_faction_picked_in_the_lobby_brings_its_own_starting_army(faction):
    """Au salon, changer de faction change aussi l'armée de départ (pas seulement les casernes) ; les autres
    commandants, le héros choisi et le joueur restent."""
    from app.sim import FACTIONS
    w = lobby_world()
    a = w.claim_commander("Anne")
    assert w.set_hero(a, "taiko") and w.set_faction(a, faction)
    assert _army_kinds(w, a) == set(FACTIONS[faction]["start"])
    assert w.humans == {a: "Anne"} and w.hero_pick[a] == "taiko"
    for o in range(1, 4):
        assert _army_kinds(w, o) == set(FACTIONS[w.faction[o]]["start"])
    b = w.claim_commander("Bob", "undead")                        # en arrivant avec une faction
    assert w.faction[b] == "undead" and _army_kinds(w, b) == set(FACTIONS["undead"]["start"])
    assert w.faction[a] == faction and _army_kinds(w, a) == set(FACTIONS[faction]["start"])


def test_joining_a_running_game_takes_the_ai_faction_and_hero():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    f = w.faction[1]
    b = w.claim_commander("Bruno", "royaume" if f == "nains" else "nains", "taiko")
    assert b == 1 and w.faction[1] == f and w.hero_pick[1] == "socle"


def test_an_abandoned_game_returns_to_the_lobby():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    run(w, 25)
    w.release_commander(a)
    run(w, EMPTY_RESET - 2)
    assert w.phase == PHASE_WAVE
    run(w, 4)
    assert w.phase == PHASE_LOBBY and w.humans == {}
    w.claim_commander("Bruno")                                  # il arrive au salon, pas au milieu d'une vague
    assert w.phase == PHASE_LOBBY


def test_a_player_returning_cancels_the_abandon_timer():
    w = lobby_world()
    a = w.claim_commander("Anne")
    w.start_game(a)
    w.release_commander(a)
    run(w, EMPTY_RESET - 5)
    w.claim_commander("Bruno")
    run(w, 20)
    assert w.phase == PHASE_PAUSE or w.phase == PHASE_WAVE


@pytest.fixture
def lobby_server(monkeypatch):
    w = lobby_world()
    monkeypatch.setattr(main.home, "world", w)     # le salon public joue ce monde
    yield w
    for owner in main.seats.expire(float("inf")):
        w.release_commander(owner)


def test_ws_session_messages(lobby_server):
    with TestClient(main.app) as client, client.websocket_connect("/ws") as ws:
        from tests.test_ws import _next_json
        assert _next_json(ws, "game")["phase"] == "lobby"
        ws.send_json({"t": "join", "name": "Anne"})
        assert _next_json(ws, "you")["owner"] is not None
        ws.send_json({"t": "session", "action": "danse"})          # action inconnue : ignorée
        ws.send_json({"t": "session", "action": "start"})
        for _ in range(60):
            game = _next_json(ws, "game")
            if game["phase"] != "lobby":
                break
        assert game["phase"] == "pause"
        ws.send_json({"t": "session", "action": "stop"})
        for _ in range(60):
            game = _next_json(ws, "game")
            if game["phase"] == "lobby":
                break
        assert game["phase"] == "lobby"
        ws.send_json({"t": "leave"})
        assert _next_json(ws, "you")["owner"] is None
