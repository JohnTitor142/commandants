"""Tableau des scores (content/scores.py) et journal des parties (app/journal.py)."""
from __future__ import annotations

import json
from datetime import UTC, datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import journal, sim
from app.content.scores import TOWER_SRC
from app.content.units import UNITS
from app.sim import Settings, World

DT = 1.0 / sim.TICK_RATE
ORC, HERO = 6, sim.HERO


def quiet(**kw) -> World:
    w = World(Settings(monsters=0, waves=20, **kw))
    w.timer = 1e9
    return w


def soldier(w: World, reg: int) -> int:
    return int(np.flatnonzero(w.alive & (w.reg == reg))[0])


def test_every_hit_point_taken_from_a_monster_is_attributed(monkeypatch):
    """Vraie mêlée (soldats, mages, héros) : dégâts attribués = PV perdus ; tués attribués = monstres morts."""
    w = World(Settings(monsters=2000, waves=0, seed=3, factions=("royaume", "nains", "elfes", "moderne")))
    monkeypatch.setattr(type(w.heroes[0].mechanic), "ai_back", -30.0)   # les héros IA au premier rang, pas derrière
    lost = [0.0]
    real = w.scores.hits

    def spy(parts, loss, hp):
        m = np.flatnonzero(w.alive & (w.team == 1) & (loss > 0))
        lost[0] += float(np.minimum(loss[m], hp[m] + loss[m]).sum())
        real(parts, loss, hp)

    w.scores.hits = spy
    for _ in range(2000):
        w.step(DT)
    assert w.kills > 100
    assert w.scores.dmg.sum() == pytest.approx(lost[0], rel=1e-6)
    assert w.scores.kills.sum() == pytest.approx(w.kills, abs=0.01)
    assert w.scores.dmg[:, HERO].sum() > 0 and w.scores.taken.sum() > 0 and w.scores.lost.sum() > 0


def test_a_kill_is_shared_by_damage_and_overkill_counts_for_nothing():
    w = quiet()
    m = w._spawn(1, ORC, 1000, 1000)
    loss, hp = np.zeros(sim.CAP), w.hp.copy()
    loss[m], hp[m] = 100.0, -60.0                         # il lui restait 40 PV
    w.scores.hits([(np.array([m, m]), np.array([0, 1]), np.array([0, 2]), np.array([75.0, 25.0]))], loss, hp)
    assert w.scores.dmg[0, 0] == pytest.approx(30) and w.scores.dmg[1, 2] == pytest.approx(10)
    assert w.scores.kills[0, 0] == pytest.approx(0.75) and w.scores.kills[1, 2] == pytest.approx(0.25)


def test_spells_go_to_the_hero_and_troop_abilities_to_their_type():
    w = quiet()
    a, b = w._spawn(1, ORC, 200, 200), w._spawn(1, ORC, 300, 200)
    w.hit_unit(1, a, 5.0)
    w.hit_units(2, np.array([b]), 7.0, src=2)
    w.step(DT)
    assert w.scores.dmg[1, HERO] == pytest.approx(5) and w.scores.dmg[2, 2] == pytest.approx(7)
    w.step(DT)                                                         # comptés une seule fois
    assert w.scores.dmg.sum() == pytest.approx(12)


def test_tower_and_spell_on_the_same_monster_are_told_apart():
    w = quiet()
    m = w._spawn(1, ORC, 200, 200)
    w.hp[m] = 1000.0
    w.hit_unit(0, m, 5.0)
    w._update_towers = lambda mons, dt: (np.add.at(w.spell_dmg, [m], 66.0), w.spell_by.__setitem__(m, 3),
                                         setattr(w, "_tower_hits", (np.array([m]), np.array([3]), np.array([66.0]))))
    w.step(DT)
    assert w.scores.dmg[0, HERO] == pytest.approx(5) and w.scores.dmg[3, TOWER_SRC] == pytest.approx(66)


def test_healing_counts_only_what_was_missing():
    w = quiet()
    u = soldier(w, 0)
    w.hp[u] -= 10.0
    w.reg_regen[0], w.reg_regen_t[0], w.reg_healer[0] = 1.0, 0.5, (2, HERO)      # la moitié des PV en 0,5 s
    for _ in range(20):
        w.step(DT)
    assert w.scores.heal[2, HERO] == pytest.approx(10) and w.scores.heal.sum() == pytest.approx(10)


def test_state_is_small_and_complete():
    w = quiet()
    w.claim_commander("Alice")
    w.gold[0] = 500.0
    assert w.give_gold(0, 1, 100)
    w.scores.dmg[0, 2] = 1234.4
    s = w.scores.state()
    row = s["rows"][0]
    assert s["t"] == "scores" and [r["owner"] for r in s["rows"]] == [0, 1, 2, 3]
    assert row["given"] == 100 and row["dmg"] == 1234 and row["units"] == [[2, 0.0, 1234, 0, 0, 0]]
    assert row["army"] == int((w.alive & (w.team == 0) & (w.reg_owner[w.reg] == 0) & (w.kind != HERO)).sum())
    json.dumps(s)


def test_journal_of_a_finished_and_of_a_stopped_game():
    w = World(Settings(monsters=0, waves=2))
    w.claim_commander("Alice")
    w.phase, w.wave, w.wave_left = "wave", 1, 0
    w.step(DT)
    w.phase, w.wave, w.wave_left = "wave", 2, 0
    w.step(DT)
    w.step(DT)
    (g,) = w.journals
    assert (g["end"], g["wave"], g["humans"]) == ("won", 2, [0])
    assert [v["wave"] for v in g["waves"]] == [1, 2] and len(g["waves"][0]["rows"]) == 4
    assert "Alice" not in json.dumps(g)
    w.restart()                                           # partie déjà finie : pas de deuxième journal
    assert len(w.journals) == 1 and not w.scores.waves
    w.restart()                                           # aucune vague jouée : rien à garder
    assert len(w.journals) == 1
    w.phase, w.wave = "wave", 1
    w.restart()
    assert [g["end"] for g in w.journals] == ["won", "stopped"]


def test_lost_game_keeps_the_interrupted_wave():
    w = World(Settings(monsters=0, waves=20))
    w.wave, w.base_hp = 7, 0
    w.step(DT)
    assert w.journals[0]["end"] == "lost" and w.journals[0]["waves"][-1]["wave"] == 7


def test_nothing_is_counted_after_the_end():
    w = World(Settings(monsters=0, waves=20, lobby=True))
    w.phase = "lost"
    w.humans[0] = "A"
    w.hit_unit(0, w._spawn(1, ORC, 200, 200), 1e9)
    w.step(DT)
    assert w.kills == 0 and w.scores.kills.sum() == 0


def test_journal_files(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(journal, "MAX_GAMES", 2)
    assert journal.recent() == []
    now = datetime(2026, 12, 24, 10, 0, 0, tzinfo=UTC)
    ids = [journal.save({"end": "won", "wave": n}, now) for n in range(3)]
    assert ids == ["20261224-100000", "20261224-100000-2", "20261224-100000-3"]
    assert len(journal.recent()) == 2 and journal.load(ids[2])["wave"] == 2
    assert journal.load("../commandants") is None and journal.load("20200101-000000") is None

    from app.main import app
    c = TestClient(app)
    assert len(c.get("/api/games").json()) == 2
    assert c.get(f"/api/games/{ids[2]}").json()["end"] == "won"
    assert c.get("/api/games/nope").status_code == 404


def test_names_of_the_sources_exist():
    assert UNITS[HERO].id == "hero" and len(UNITS) == TOWER_SRC
