"""Composition des vagues par arrivée, annoncée pendant la pause puis lâchée telle quelle, et fiches du bestiaire."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.accounts import Accounts
from app.content.bestiary import MONSTER_IDS, bestiary
from app.content.units import KIND_INDEX, KIND_STATS, MONSTER_KINDS
from app.sim import PHASE_PAUSE, PHASE_WAVE, WAVE_FOCUS, Settings, World, wave_plan, wave_special


def _world(**kw) -> World:
    return World(Settings(waves=20, map="carrefour", seed=3, **kw))


def _announced(w: World) -> Counter:
    return Counter({(s["spawn"], k): n for s in w.incoming_state() for k, n in s["n"]})


@pytest.mark.parametrize("wave", [1, 5, 10])
def test_the_wave_releases_exactly_what_was_announced(wave):
    w = _world()
    w.wave = wave - 1
    w._pick_focus()
    announced = _announced(w)
    assert sum(announced.values()) == w.game_state()["next"][1]       # le total annoncé = la somme des vignettes
    released: Counter = Counter()
    real = w._spawn_monsters

    def spy(n, special=None, spawn=None):
        assert n == 0 and spawn is not None
        released.update((spawn, k) for k in special)
        real(n, special, spawn)

    w._spawn_monsters = spy
    w.timer = 0.01
    for _ in range(3000):
        w._update_waves(0.05, 0)
        w.tick += 1
        w.alive[w.team == 1] = False                                   # place libre : on ne teste que les lâchers
        if w.phase == PHASE_WAVE and w.wave_left == 0 and not w.wave_queue:
            break
    assert released == announced


def test_roster_matches_the_plan_and_favours_the_main_side():
    w = _world()
    for wave in (3, 8, 20):
        w._draw_roster(wave)
        _, count, share = wave_plan(wave)
        assert w.next_base.sum() == count and np.all(np.abs(w.next_base.sum(axis=0) - share * count) < 1)
        assert Counter(k for k, _ in w.next_queue) == Counter(wave_special(wave))
        part = w.next_base[w.next_focus].sum() / count
        assert part == pytest.approx(WAVE_FOCUS + (1 - WAVE_FOCUS) / len(w.map.spawns), abs=0.05)


def test_incoming_only_during_the_pause():
    w = _world()
    assert w.phase == PHASE_PAUSE and len(w.incoming_state()) == len(w.map.spawns)
    first = next(s for s in w.incoming_state() if s["main"])
    assert first["spawn"] == w.next_focus and first["dir"] == w.focus_state()["dir"]
    w.wave = 4
    w._pick_focus()
    assert any(s["n"][0][0] == KIND_INDEX["mother"] for s in w.incoming_state())       # le boss en tête
    w.wave = 0
    w._pick_focus()
    w.timer = 0.01
    w.step(0.05)
    assert w.phase == PHASE_WAVE and w.incoming_state() == []
    assert World(Settings(waves=0)).incoming_state() == []                  # horde sans fin : rien à annoncer


def test_present_lists_the_kinds_on_the_field():
    w = _world()
    assert w.game_state()["present"] == []
    w._spawn(1, KIND_INDEX["troll"], 900.0, 900.0)
    assert w.game_state()["present"] == [KIND_INDEX["troll"]]


def test_bestiary_has_one_true_sheet_per_monster():
    ks = KIND_STATS.copy()
    ks[KIND_INDEX["orc"], 1] = 630.0                                        # PV réglés au salon
    sheets = {s["id"]: s for s in bestiary(ks)}
    assert set(sheets) == MONSTER_IDS and len(sheets) == len(MONSTER_KINDS)
    assert sheets["orc"]["hp"] == 630 and [KIND_INDEX["spear"], 1.5] in sheets["orc"]["weak"]
    assert sheets["bat"]["fly"] and sheets["mother"]["boss"] and sheets["shaman"]["heal"] > 0
    assert [a["name"] for a in sheets["warlord"]["attacks"]][0] == "Ruée" and sheets["rat"]["attacks"] == []
    assert sheets["mother"]["splits"] == [KIND_INDEX["jelly"], 8]


def test_account_bestiary_only_grows(tmp_path):
    db = Accounts(tmp_path / "a.db")
    token, _ = db.register("Roland", "durandal!")
    me = db.account_for(token)
    assert db.bestiary(me) == []
    assert db.add_bestiary(me, {"rat", "orc"}) == ["orc", "rat"]
    db.add_bestiary(me, {"bat"})
    assert Accounts(tmp_path / "a.db").bestiary(me) == ["bat", "orc", "rat"]      # relu du disque


def test_bestiary_column_is_added_to_an_old_database(tmp_path):
    db = Accounts(tmp_path / "a.db")
    token, _ = db.register("Roland", "durandal!")
    with db._db() as conn:
        conn.execute("ALTER TABLE accounts DROP COLUMN bestiary")
    old = Accounts(tmp_path / "a.db")
    assert old.bestiary(old.account_for(token)) == []


def test_http_bestiary_route(monkeypatch):
    monkeypatch.setattr(main, "accounts", Accounts(":memory:"))
    client = TestClient(main.app)
    assert client.put("/api/bestiary", json={"seen": ["rat"]}).status_code == 401
    data = client.post("/api/register", json={"name": "Olivier", "password": "hauteclaire"}).json()
    assert data["bestiary"] == []
    auth = {"Authorization": f"Bearer {data['token']}"}
    r = client.put("/api/bestiary", json={"seen": ["rat", "licorne", "sword"]}, headers=auth)
    assert r.json() == {"bestiary": ["rat"]}                                 # inconnus et troupes ignorés
    assert client.get("/api/me", headers=auth).json()["bestiary"] == ["rat"]


async def _record(present):
    await main.record_bestiary(main.home, present)


def test_a_seated_account_learns_what_it_meets(monkeypatch):
    import asyncio
    db = Accounts(":memory:")
    monkeypatch.setattr(main, "accounts", db)
    token, _ = db.register("Turpin", "almace77")
    me = db.account_for(token)
    monkeypatch.setattr(main.home, "account_of", {0: me})
    monkeypatch.setattr(main, "met", {})
    asyncio.run(_record([KIND_INDEX["rat"], KIND_INDEX["orc"]]))
    assert db.bestiary(me) == ["orc", "rat"]
    calls = []
    monkeypatch.setattr(db, "add_bestiary", lambda *a: calls.append(a))
    asyncio.run(_record([KIND_INDEX["rat"]]))
    assert not calls                                                          # rien de neuf : la base n'est pas touchée
