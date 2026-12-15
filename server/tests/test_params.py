"""Paramètres de partie réglés au salon : bornes, effet sur les stats, or et PV des IA seulement."""
from __future__ import annotations

import numpy as np

from app.content.units import HP, SPEED
from app.sim import GOBLIN, PHASE_LOBBY, PHASE_PAUSE, SWORD, TICK_RATE, Settings, World

DT = 1.0 / TICK_RATE


def lobby_world() -> World:
    w = World(Settings(monsters=0, lobby=True))
    w.claim_commander("Anne")
    return w


def test_params_only_in_the_lobby_and_by_a_seated_player():
    w = lobby_world()
    assert not w.set_params(1, {"monster_hp": 2.0})                 # personne n'est assis sur le commandant 1
    assert w.set_params(0, {"monster_hp": 2.0})
    assert w.s.monster_hp == 2.0 and w.phase == PHASE_LOBBY
    w.start_game(0)
    assert w.phase == PHASE_PAUSE
    assert not w.set_params(0, {"monster_hp": 3.0})                 # plus après le départ
    assert w.s.monster_hp == 2.0


def test_params_are_clamped_and_unknown_names_ignored():
    w = lobby_world()
    assert w.set_params(0, {"monster_speed": 99.0, "nope": 5.0})
    assert w.s.monster_speed == 1.5
    assert not w.set_params(0, {"nope": 5.0})
    assert not w.set_params(0, {"monster_speed": 1.5})              # déjà cette valeur


def test_params_rebuild_the_stat_table_and_keep_the_players():
    w = lobby_world()
    base_hp, base_speed = w.ks[GOBLIN, HP], w.ks[SWORD, SPEED]
    w.set_params(0, {"monster_hp": w.s.monster_hp * 2, "troop_speed": w.s.troop_speed * 0.5})
    assert w.ks[GOBLIN, HP] == 2 * base_hp and w.ks[SWORD, SPEED] == 0.5 * base_speed
    assert w.humans == {0: "Anne"}
    assert w.static_info()["params"]["monster_hp"][0] == w.s.monster_hp


def test_ai_gold_and_hp_bonus_do_not_touch_humans():
    w = lobby_world()
    w.set_params(0, {"ai_gold": 3.0, "ai_hp": 2.0})
    assert w._gold_mult().tolist() == [1.0, 3.0, 3.0, 3.0]
    # Mêmes coups sur un soldat humain (commandant 0) et un soldat IA (commandant 1) : l'IA perd deux fois moins
    w.start_game(0)
    sold = np.flatnonzero(w.alive & (w.team == 0))
    mine = sold[w.reg_owner[w.reg[sold]] == 0][0]
    ai = sold[w.reg_owner[w.reg[sold]] == 1][0]
    h0 = w.hp.copy()
    w.x[[mine, ai]] = w.x[[mine, ai]]                                   # (positions inchangées)
    w.spell_dmg[[mine, ai]] = 10.0
    w.spell_by[[mine, ai]] = 0
    w.step(DT)
    lost_h, lost_ai = h0[mine] - w.hp[mine], h0[ai] - w.hp[ai]
    assert lost_h > 0 and abs(lost_ai - lost_h / 2) < 1e-6
