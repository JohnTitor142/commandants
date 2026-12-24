"""Augmentations (content/augments.py) : tirage, choix, vote et effets."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.content import augments as ag
from app.content.units import DPS, HP, KIND_INDEX
from app.sim import ARCHER, HERO, KNIGHT, SPEAR, SWORD, Settings, World
from tests.test_sim import DT


def _world(humans=(0, 1), **kw):
    w = World(Settings(monsters=0, waves=20, **kw))
    w.humans.update({o: "J" for o in humans})
    return w


def _end_wave(w, wave=3):
    """La vague `wave` vient d'être nettoyée : la pause commence."""
    w.wave, w.phase, w.wave_left, w.wave_queue = wave, sim.PHASE_WAVE, 0, []
    w.tick = 0
    w._update_waves(DT, 0)
    assert w.phase == sim.PHASE_PAUSE
    return w


def _give(w, owner, *cards):
    for c in cards:
        w.aug.own[owner].append(c)
        w.aug._gain(owner, c)


def _team(w, card):
    w.aug.team.append(card)
    w.aug._gain_team(card)


def _regs(w, owner, kind):
    return np.flatnonzero((w.reg_owner == owner) & (w.reg_kind == kind) & (w.reg_state == sim.REG_LINE))


# --- Choix et vote
def test_a_draft_opens_every_three_waves_only():
    for wave, opened in ((1, False), (3, True), (4, False), (18, True)):
        w = _end_wave(_world(), wave)
        assert bool(w.aug.vote_offer) is opened
        assert (w.timer == ag.DRAFT_PAUSE) is opened
    assert not _end_wave(_world(augments=False)).aug.vote_offer


def test_one_card_per_family_and_no_useless_card():
    w = _end_wave(_world())
    assert [ag.BY_ID[c].family for c in w.aug.offer[0]] == list(ag.FAMILIES)
    assert len(w.aug.vote_offer) == 3 and "holy" not in w.aug.vote_offer         # château intact
    assert not w.aug._useful(0, "twin")                                          # pas de tour
    b = w._add_building(sim.TOWER, 0, w.bx + 400, w.by, done=True)
    assert b >= 0 and w.aug._useful(0, "twin") and not w.aug._useful(1, "twin")


def test_the_ai_picks_at_once_and_players_have_time():
    w = _end_wave(_world())
    assert [len(c) for c in w.aug.own] == [0, 0, 1, 1]
    assert w.aug.waiting() == [0, 1]
    assert not _end_wave(_world(humans=())).aug.vote_offer                       # que des IA : réglé tout de suite


def test_pick_is_final_and_limited_to_the_offer():
    w = _end_wave(_world())
    offer = list(w.aug.offer[0])
    other = next(a.id for a in ag.AUGMENTS if a.id not in offer)
    assert not w.aug.pick(0, other)
    assert w.aug.pick(0, offer[1]) and not w.aug.pick(0, offer[0])
    assert w.aug.own[0] == [offer[1]]


def test_the_vote_follows_the_players_then_the_pause_shortens():
    w = _end_wave(_world(humans=(0, 1, 2)))
    card, other = w.aug.vote_offer[:2]
    for o in (0, 1, 2):
        w.aug.pick(o, w.aug.offer[o][0])
    w.aug.vote(0, other)
    w.aug.vote(0, card)                                                          # il change d'avis
    w.aug.vote(1, other)
    assert not w.aug.vote(3, other) and not w.aug.team                           # une IA ne vote pas
    w.aug.vote(2, card)
    assert w.aug.team == [card] and not w.aug.vote_offer
    w._update_waves(DT, 0)
    assert w.timer < ag.DRAFT_PAUSE - 10


def test_no_answer_is_drawn_at_the_end_of_the_pause():
    w = _end_wave(_world())
    w.aug.vote(0, w.aug.vote_offer[2])
    want = w.aug.votes[0]
    w.timer = 0.0
    w._update_waves(DT, 0)
    assert w.phase == sim.PHASE_WAVE and w.aug.team == [want]
    assert [len(c) for c in w.aug.own] == [1, 1, 1, 1] and not any(w.aug.offer)


def test_a_player_who_leaves_does_not_block_the_others():
    w = _end_wave(_world())
    w.aug.pick(0, w.aug.offer[0][0])
    w.aug.vote(0, w.aug.vote_offer[0])
    w.release_commander(1)
    w._update_waves(DT, 0)
    assert w.aug.team and len(w.aug.own[1]) == 1


def test_cards_never_come_twice_and_a_new_game_starts_clean():
    w = _world(humans=())
    for wave in (3, 6, 9, 12, 15, 18):
        _end_wave(w, wave)
    assert all(len(set(c)) == len(c) == 6 for c in w.aug.own) and len(set(w.aug.team)) == 6
    w.restart()
    assert w.aug.team == [] and w.aug.own == [[], [], [], []] and (w.reg_cost == sim.REG_COST).all()


def test_messages():
    w = _end_wave(_world())
    st = w.game_state()["augs"]
    assert st["vote"]["wait"] == [0, 1] and st["vote"]["cards"] == w.aug.vote_offer
    me = w.player_state(0)["augs"]
    assert me["offer"] == w.aug.offer[0] and me["mods"] == {"reg": 1.0, "def": 1.0, "time": 1.0, "regs": 0}
    assert set(w.static_info()["augments"]) == {a.id for a in ag.AUGMENTS}
    w.fx_out.clear()
    w.aug.pick(0, me["offer"][0])
    assert w.fx_out == [{"t": "augment", "owner": 0, "id": me["offer"][0]}]


# --- Effets
def test_army_cards():
    w = _world()
    _give(w, 0, "steel", "eagle", "last", "banner", "veteran", "shock")
    assert w.res_atk[0, SWORD] == pytest.approx(1.15) and w.res_atk[0, ARCHER] == 1 and w.res_atk[1, SWORD] == 1
    r, other = int(_regs(w, 0, SPEAR)[0]), int(_regs(w, 1, SPEAR)[0])
    w.step(DT)
    assert w.f_reach[r] == pytest.approx(1.12) and w.f_reach[other] == 1 and w.f_atk[r] == 1
    w.reg_alive[r] = 19
    w._update_factions(DT)
    assert w.f_atk[r] == pytest.approx(1.3)
    assert w.max_regs(0) == w.max_regs(1) + 1
    assert w.aug.xp_mult().tolist() == [1.5, 1, 1, 1]
    assert w.aug.charge_time(np.array([r, other])).tolist() == [2.0, 0.0]


def test_last_stand_ignores_a_regiment_still_leaving_the_barracks():
    w = _world()
    _give(w, 0, "last")
    r = w._new_regiment(0, KNIGHT, 1000.0, 1000.0, 0.0, state=sim.REG_LINE)
    w.reg_alive[r] = 2
    w._update_factions(DT)
    assert w.f_atk[r] == 1


def test_economy_cards():
    w = _world()
    gold = float(w.gold[0])
    _give(w, 0, "chest", "picks", "mason", "hunt", "levy")
    assert w.gold[0] == gold + 600 and w.res_mine[0] == pytest.approx(1.25) and w.res_bld[0] == pytest.approx(0.8)
    assert w.aug.build_speed(0) == 1.4 and w.aug.bounty().tolist() == [1.2, 1, 1, 1]
    w.gold[0] = 1000
    w.aug.wave_end()
    assert w.gold[0] == 1050
    w.gold[0] = 9000
    w.aug.wave_end()
    assert w.gold[0] == 9100
    assert w.recruit(0, SPEAR) and w.recruit(1, SPEAR)
    w._update_recruits()
    out = [r for r in range(len(w.reg_todo)) if w.reg_todo[r]]
    t = {int(w.reg_owner[r]): w.reg_interval[r] for r in out}
    assert t[0] == pytest.approx(t[1] * 2 / 3)


def test_twin_towers_hit_two_monsters():
    for card, hits in (("", 1), ("twin", 2)):
        w = _world()
        if card:
            _give(w, 0, card)
        b = w._add_building(sim.TOWER, 0, w.bx + 400, w.by, done=True)
        w.b_shot_t[b] = 99
        foes = [w._spawn(1, KIND_INDEX["orc"], w.b_x[b] + 60 + 40 * i, w.b_y[b]) for i in range(3)]
        w._update_towers(np.array(foes), DT)
        assert (w.spell_dmg[foes] > 0).tolist() == [i < hits for i in range(3)]


def test_hero_cards():
    w = _world()
    _give(w, 0, "mind", "presence", "breath", "giant", "return", "savior")
    assert w.heroes[0].stats[sim.Stat.COOLDOWN_REDUCTION] == pytest.approx(0.2)
    r = int(_regs(w, 0, SPEAR)[0])
    u = w.hero_unit(0)
    w.x[u], w.y[u] = w.reg_cx[r] + 100, w.reg_cy[r]
    w._update_factions(DT)
    assert w.f_atk[r] == pytest.approx(1.12) and w.f_atk[w.hero_reg[0]] == 1
    g = w.aug.giants(np.array([0, 0, 1]), np.array([KIND_INDEX["warlord"], KIND_INDEX["rat"], KIND_INDEX["troll"]]))
    assert g.tolist() == [1.4, 1.0, 1.0]
    w.aug.rescued(r, 0)
    assert w.reg_regen[r] * w.reg_regen_t[r] == pytest.approx(0.25)
    w.spell_dmg[u], w.spell_by[u] = 1e6, 1
    w.step(DT)
    assert w.alive[u] and w.hp[u] == pytest.approx(0.3 * w.heroes[0].hp_max, rel=0.05)   # second souffle…
    w.spell_dmg[u], w.spell_by[u] = 1e6, 1
    w.step(DT)
    assert not w.alive[u]                                                        # … une seule fois par vague
    assert w.hero_respawn[0] == pytest.approx(sim.hero_respawn_delay(w.wave) / 2, abs=0.2)


def test_hero_hits_bosses_harder():
    lost = []
    for card in ((), ("giant",)):
        w = _world()
        _give(w, 0, *card)
        u = w.hero_unit(0)
        foe = w._spawn(1, KIND_INDEX["troll"], w.x[u] + 20, w.y[u])
        before = w.hp[foe]
        w.step(DT)
        lost.append(before - w.hp[foe])
        assert w.kind[u] == HERO
    assert lost[0] > 0 and lost[1] == pytest.approx(1.4 * lost[0])


def test_team_cards():
    w = _world()
    w.base_hp = 270
    _team(w, "holy")
    assert w.base_hp == 300                                                      # jamais au-delà du maximum
    before = int(w.next_base.sum())
    _team(w, "rush")
    assert int(w.next_base.sum()) == pytest.approx(before * 1.1, abs=1) and (w.res_mine == 1.3).all()
    hp = w.ks[KIND_INDEX["warlord"], HP]
    dps = w.ks[KIND_INDEX["warlord"], DPS]
    _team(w, "bounty")
    assert w.ks[KIND_INDEX["warlord"], HP] == pytest.approx(1.3 * hp) and w.ks[KIND_INDEX["warlord"], DPS] == dps
    gold = w.gold.copy()
    w.aug.bosses_down(2)
    assert (w.gold == gold + 1000).all()
    _team(w, "vigil")
    assert _end_wave(w, 1).timer == sim.WAVE_PAUSE + 10


def test_hot_blood_and_brothers():
    w = _world()
    _team(w, "hot")
    _team(w, "brothers")
    a, b = int(_regs(w, 0, SPEAR)[0]), int(_regs(w, 1, SPEAR)[0])
    for r in np.flatnonzero(~w.reg_hero):
        w.reg_cx[r] = 300.0 * r
    w._update_factions(DT)
    alone = float(w.f_morale[a])
    assert w.f_atk[a] == pytest.approx(1.2) and w.f_taken[w.hero_reg[0]] == 1
    w.reg_cx[b], w.reg_cy[b] = w.reg_cx[a] + 200, w.reg_cy[a]
    w._update_factions(DT)
    assert w.f_morale[a] <= 0.8 * alone + 1e-9


def test_all_for_the_line_changes_prices():
    w = _world()
    _team(w, "line")
    w.gold[0] = 1000
    assert w.recruit(0, SPEAR)
    assert w.gold[0] == 1000 - 0.8 * sim.REG_COST[SPEAR]
    b = next(b for b, q in w.b_queue.items() if q)
    w.cancel_recruit(0, b, 0)
    assert w.gold[0] == 1000                                                     # rendu au prix payé
    assert w.building_cost(sim.TOWER) == 1.5 * sim.BUILDINGS[sim.TOWER].cost
    assert w.building_cost(sim.WORKSHOP) == sim.BUILDINGS[sim.WORKSHOP].cost
    assert w.player_state(0)["augs"]["mods"]["reg"] == 0.8


def test_night_pact_only_at_night():
    w = _world()
    _team(w, "pact")
    w.day_t = 0.25
    assert w.aug.monster_speed() == 1 and (w.aug.bounty() == 1).all()
    w.day_t = 0.75
    assert w.aug.monster_speed() == 1.15 and (w.aug.bounty() == 1.4).all()
