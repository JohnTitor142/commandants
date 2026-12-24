"""Reliques (content/relics.py) : ce qui les lâche, ramasser, poser, donner, et l'effet de chacune."""
from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from app import sim
from app.content import relics as rl
from app.content.stats import Stat
from app.content.units import KIND_INDEX
from app.models import client_msg
from app.sim import ORC, Settings, World
from tests.test_hero import hero_unit, put_hero
from tests.test_sim import DT

X, Y = 2000.0, 1300.0


def make(*relics, humans=(0, 1), level=6):
    """Partie sans monstres ni vagues ; le héros du commandant 0 est loin du QG et porte ces reliques."""
    w = World(Settings(monsters=0, waves=0, seed=1))
    w.humans.update({o: "J" for o in humans})
    w.heroes[0].level = level
    w.heroes[0].refresh()
    w._apply_hero_stats(0)
    put_hero(w, 0, X, Y)
    w.hp[hero_unit(w, 0)] = w.heroes[0].hp_max
    w.heroes[0].mana = w.heroes[0].mana_max
    for r in relics:
        w.relics._gain(0, r)
    return w


def run(w, secs):
    for _ in range(round(secs / DT)):
        w.step(DT)


def kill(w, kind, x, y, by=0):
    u = w._spawn(1, kind, x, y)
    w.hit_unit(by, u, 1e7)
    w.step(DT)
    return u


def test_catalogue():
    assert len(rl.BY_ID) == len(rl.RELICS) == 12 and rl.CASTLE_R == sim.REFILL_R
    assert World(Settings(monsters=0)).static_info()["relics"]["ember"]["name"] == "Cœur de braise"


def test_a_boss_drops_two_relics_where_it_dies_and_never_twice_the_same():
    w = make()
    kill(w, KIND_INDEX["orc"], 2300, 1300)
    kill(w, KIND_INDEX["queen"], 2300, 1300)               # laisser éclore un nid ne rapporte rien
    assert not w.relics.ground
    kill(w, sim.WARLORD, 2300, 1300)
    g = w.game_state()["relics"]["ground"]
    assert len(g) == 2 and all(abs(r["x"] - 2300) < 120 and abs(r["y"] - 1300) < 80 for r in g)
    w.relics._gain(1, next(r for r in rl.BY_ID if r not in {q["id"] for q in g}))
    for _ in range(8):
        w.relics.drop(2100, 1500, 2)
    ids = [r["id"] for r in w.relics.ground] + w.relics.own[1]
    assert sorted(ids) == sorted(rl.BY_ID)                       # toutes sorties, une seule fois


def test_a_razed_nest_drops_one_quarter_of_the_time():
    w = make()
    n = 0
    for _ in range(200):
        w.relics.nest_razed(2300, 1300)
        n += len(w.relics.ground)
        w.relics.ground.clear()
    assert 30 < n < 72


def test_a_hero_picks_up_by_walking_on_it_up_to_two():
    w = make()
    w.relics.drop(X, Y, 1)
    w.relics.drop(X + 5, Y, 1)
    w.relics.drop(X, Y + 5, 1)
    w.step(DT)
    assert len(w.relics.own[0]) == 2 and len(w.relics.ground) == 1
    assert [f["stage"] for f in w.fx_out if f.get("t") == "relic"].count("pick") == 2


def test_ai_heroes_do_not_pick_up():
    w = make(humans=(1,))
    w.relics.drop(X, Y, 1)
    w.step(DT)
    assert w.relics.own[0] == [] and len(w.relics.ground) == 1


def test_putting_down_lets_someone_else_take_it_but_not_me_at_once():
    w = make("boots")
    assert not w.relics.put(0, "ember") and w.relics.put(0, "boots")
    run(w, 0.5)
    assert w.relics.own[0] == [] and w.relics.ground[0]["id"] == "boots"
    put_hero(w, 1, X, Y)
    w.step(DT)
    assert w.relics.own[1] == ["boots"]
    w = make("boots")
    w.relics.put(0, "boots")
    put_hero(w, 0, X + 200, Y)
    w.step(DT)
    put_hero(w, 0, X, Y)
    w.step(DT)
    assert w.relics.own[0] == ["boots"]                          # il est parti, puis revenu


def test_giving_needs_the_castle_and_a_free_slot():
    w = make("boots", "giant")
    assert not w.relics.give(0, 2, "boots")                      # trop loin du château
    put_hero(w, 0, w.bx + 200, w.by)
    assert not w.relics.give(0, 0, "boots")
    assert w.relics.give(0, 2, "boots") and w.relics.own[2] == ["boots"]      # une IA la garde
    w.relics._gain(2, "ember")
    assert not w.relics.give(0, 2, "giant") and w.relics.own[0] == ["giant"]


def test_a_dead_hero_keeps_them_and_cannot_drop():
    w = make("giant")
    w.hp[hero_unit(w, 0)] = -1
    w.step(DT)
    assert w.relics.own[0] == ["giant"] and not w.relics.put(0, "giant")


def test_stats_relics_come_and_go_without_healing():
    w = make()
    u, h = hero_unit(w, 0), w.heroes[0]
    base, speed = h.hp_max, h.stat(Stat.MOVE_SPEED)
    w.hp[u] = base / 2
    w.relics._gain(0, "giant")
    w.relics._gain(0, "boots")
    assert h.hp_max == pytest.approx(1.3 * base) and w.hp[u] == pytest.approx(0.65 * base)
    assert h.stat(Stat.MOVE_SPEED) == pytest.approx(1.3 * speed)
    w.relics.put(0, "giant")
    w.relics.put(0, "boots")
    assert h.hp_max == pytest.approx(base) and w.hp[u] == pytest.approx(base / 2)
    assert h.stat(Stat.MOVE_SPEED) == pytest.approx(speed)


def test_ember_burns_and_frost_slows_only_nearby():
    w = make("ember", "frost")
    near, far = w._spawn(1, ORC, X + 100, Y), w._spawn(1, ORC, X + 600, Y)
    w.hp[[near, far]] = 1e6
    run(w, 0.6)
    assert w.burn_t[near] > 0 and w.slow[near] == pytest.approx(0.7)
    assert w.burn_t[far] == 0 and w.slow[far] == 1


def _regiment(w, owner, x, y):
    r = next(int(i) for i in np.flatnonzero(w.troop_regs()) if w.reg_owner[i] == owner)
    w.reg_cx[r], w.reg_cy[r] = x, y
    return r


def test_crown_helps_nearby_regiments_even_allied():
    w = make("crown")
    mine, ally = _regiment(w, 0, X, Y), _regiment(w, 1, X, Y)
    w.f_atk[:] = w.f_morale[:] = 1.0
    w.relics.factors()
    assert w.f_atk[mine] == w.f_atk[ally] == pytest.approx(1.12) and w.f_morale[ally] == pytest.approx(0.75)
    assert (w.f_atk == 1).sum() >= len(w.f_atk) - 2


def test_seed_heals_soldiers():
    w = make("seed")
    r = _regiment(w, 1, X, Y)
    u = np.flatnonzero(w.alive & (w.reg == r))
    w.hp[u] *= 0.5
    before = w.hp[u].sum()
    w.relics.t = rl.PULSE
    w.relics.step(DT)
    assert w.hp[u].sum() > before


def test_horn_echo_and_hourglass_react_to_spells():
    w = make("horn", "echo")
    r = _regiment(w, 1, X, Y)
    w.reg_morale[r] = 20
    h = w.heroes[0]
    mana = h.mana_max
    for i in range(1, 5):
        h.mana, h.cooldowns[0] = mana, 0.0
        assert w.cast(0, 0, X + 50, Y) is not None
        assert (h.cooldowns[0] == 0 and h.mana == mana) == (i == 4)
    assert w.reg_morale[r] == 40
    w = make("hourglass")
    h = w.heroes[0]
    h.cooldowns = [9.0, 9.0, 9.0, 0.0]
    assert w.cast(0, 3, X, Y) is not None
    assert h.cooldowns[:3] == [0, 0, 0] and h.cooldowns[3] > 0


def test_chalice_heals_on_kills_and_purse_pays_only_a_living_hero():
    w = make("chalice", "purse")
    u = hero_unit(w, 0)
    w.heroes[0].mods.add("test", Stat.HP_REGEN, mult=0.0)
    w.heroes[0].refresh()
    w.hp[u] = 100
    kill(w, ORC, X + 400, Y)
    assert w.hp[u] == pytest.approx(100 + 0.004 * w.heroes[0].hp_max)
    g = w.gold_earned[0]
    run(w, 2)
    assert w.gold_earned[0] - g == pytest.approx(3, abs=0.1)
    w.hp[u] = -1
    w.step(DT)
    g = w.gold_earned[0]
    run(w, 1)
    assert w.gold_earned[0] == g


def test_blade_finishes_the_wounded_but_not_bosses():
    w = make("blade")
    hurt, fine = w._spawn(1, ORC, X + 400, Y), w._spawn(1, ORC, X + 450, Y)
    boss = w._spawn(1, sim.WARLORD, X + 500, Y)
    full = w.ks[ORC, 0]
    w.hp[hurt], w.hp[boss] = 0.3 * full, 0.3 * w.ks[sim.WARLORD, 0]
    units = np.array([hurt, fine, boss])
    assert w.relics.blade(np.zeros(3, dtype=int), units).tolist() == [1.6, 1, 1]
    assert w.relics.blade(np.ones(3, dtype=int), units).tolist() == [1, 1, 1]


def test_a_new_game_starts_without_relics():
    w = make("boots")
    w.relics.drop(X + 500, Y, 2)
    w.restart()
    assert w.relics.state() == {"own": [[], [], [], []], "ground": []}


def test_message():
    assert client_msg.validate_json('{"t":"relic","id":"boots"}').to is None
    assert client_msg.validate_json('{"t":"relic","id":"boots","to":2}').to == 2
    with pytest.raises(ValidationError):
        client_msg.validate_json('{"t":"relic","id":"boots","to":4}')
