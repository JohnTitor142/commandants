"""Horde orque (23/12/2026, docs/FICHES_FACTIONS.md § 6) : la fureur monte au combat et retombe au repos ; tambours,
compétences, sortie des loups d'une IA."""
import math

import numpy as np
import pytest

from app import sim
from app.content.factions import orcs
from app.content.units import KIND_ABILITIES, KIND_SIZE
from app.models import client_msg

DT = 1.0 / sim.TICK_RATE


@pytest.fixture
def w():
    """Commandant 0 orque, tenu par un joueur ; sans horde."""
    w = sim.World(sim.Settings(monsters=0, factions=("orcs",) + ("royaume",) * (sim.OWNERS - 1)))
    assert w.claim_commander("joueur") == 0
    return w


def reg(w, kind, nth=0):
    r = np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == 0) & (w.reg_state == sim.REG_LINE))
    return int(r[nth])


def add(w, kind, near, dist):
    """Un nouveau régiment du commandant 0, à `dist` px derrière le régiment `near`."""
    f = float(w.reg_face[near])
    r = w._new_regiment(0, kind, float(w.reg_cx[near]) - math.cos(f) * dist, float(w.reg_cy[near]) - math.sin(f) * dist,
                        f, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[kind])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = KIND_SIZE[kind]
    return r


def foe(w, r, dist, kind=sim.ORC, hp=1e6, side=0.0):
    f = float(w.reg_face[r])
    u = w._spawn(1, kind, float(w.reg_cx[r]) + math.cos(f) * dist - math.sin(f) * side,
                 float(w.reg_cy[r]) + math.sin(f) * dist + math.cos(f) * side)
    w.hp[u] = hp
    return u


def run(w, secs):
    for _ in range(round(secs / DT)):
        w.step(DT)


def fury(w, r, value):
    w.reg_gauge[r] = value
    w._update_factions(0.0)


def alone(w, *keep):
    """Écarte les autres régiments (et les héros) : ils ne se mêlent pas du combat."""
    for r in np.flatnonzero((w.reg_state == sim.REG_LINE) & ~w.reg_hero):
        if r not in keep:
            w.alive[w.reg == r] = False
            w._free_regiment(int(r))
    w.alive[w.kind == sim.HERO] = False
    w.vacant = [[] for _ in range(sim.OWNERS)]


# ------------------------------------------------------------------ la jauge
def test_steps_change_damage_speed_and_morale_even_when_cold(w):
    g, sword = reg(w, sim.GRUNT), int(np.flatnonzero(w.reg_kind == sim.SWORD)[0])
    seen = []
    for v in (0, 24, 25, 60, 100):
        fury(w, g, v)
        seen.append([round(float(x[g]), 2) for x in (w.f_atk, w.f_speed)] + [float(w._morale_factor()[g])])
    assert seen == [[0.85, 1.0, 1.2], [0.85, 1.0, 1.2], [1.1, 1.05, 1.0], [1.35, 1.15, 0.5], [1.7, 1.25, 0.25]]
    assert w.f_atk[sword] == w.f_speed[sword] == w._morale_factor()[sword] == 1.0


@pytest.mark.parametrize("kind, dist", [(sim.GRUNT, 15), (sim.JAVELIN, 100)])
def test_fury_rises_while_hitting_in_melee_or_from_afar(w, kind, dist):
    r = reg(w, kind)
    alone(w, r)
    w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
    foe(w, r, dist)
    run(w, 10)
    assert w.reg_gauge[r] == pytest.approx(15.0, abs=0.5)


def test_fury_rises_when_only_struck(w):
    r = reg(w, sim.GRUNT)
    alone(w, r)
    w.ks[sim.GRUNT, sim.DPS] = 0.0
    w.ks[sim.GRUNT, sim.REACH] = 1.0                                 # ils ne peuvent rien toucher
    w.ks[sim.ORC, sim.SPEED] = 0.0
    w.ks[sim.ORC, sim.DPS] = 0.1
    foe(w, r, 15)
    run(w, 4)
    assert w.reg_gauge[r] == pytest.approx(6.0, abs=0.5)


def test_kills_are_shared_and_capped_at_four_a_second(w):
    a, b = reg(w, sim.GRUNT, 0), reg(w, sim.GRUNT, 1)
    rule = w.rules["orcs"]
    ua, ub = (np.flatnonzero(w.alive & (w.reg == r))[0] for r in (a, b))
    target = np.full(sim.CAP, -1)
    m = foe(w, a, 15)
    target[[ua, ub]] = m
    dead = np.zeros(sim.CAP, dtype=bool)
    dead[m] = True
    rule.kills(np.array([ua, ub]), target, dead)
    assert rule.due[a] == rule.due[b] == 0.5
    rule.due[a], rule.due[b] = 100.0, 0.0
    ups = []
    for _ in range(20):
        rule.busy[a] = True
        rule.update(DT)
        ups.append(float(w.reg_gauge[a]))
    assert ups[-1] == pytest.approx(4.0)                              # 1,5 de combat + 2,5 de tués
    assert w.reg_gauge[b] == 0.0


def test_fury_cools_after_five_seconds_and_three_times_slower_near_drums(w):
    g = reg(w, sim.GRUNT)
    w.reg_gauge[g] = 100.0
    w.rules["orcs"].calm[g] = 0.0
    run(w, 5)
    assert w.reg_gauge[g] == pytest.approx(100.0, abs=0.5)
    run(w, 10)                                                       # la pause de 15 s entre deux vagues
    assert w.reg_gauge[g] == pytest.approx(50.0, abs=1.0)
    d = add(w, sim.DRUMMER, g, 200)
    w.reg_gauge[g] = 100.0
    run(w, 10)
    assert w.reg_gauge[g] == pytest.approx(100 - 50 / 3, abs=1.0)
    assert w.game_state()["fury"][g] == 1
    f = float(w.reg_face[g])
    w.reg_cx[d] -= math.cos(f) * 150                                 # 350 px : trop loin
    w.reg_tx[d], w.reg_ty[d] = w.reg_cx[d], w.reg_cy[d]
    before = float(w.reg_gauge[g])
    run(w, 1)
    assert before - w.reg_gauge[g] == pytest.approx(5.0, abs=0.3)


def test_other_factions_have_no_fury_and_a_new_regiment_starts_cold(w):
    r = reg(w, sim.GRUNT)
    fury(w, r, 80)
    w.rules["orcs"].hold[r] = 9.0
    alone(w)
    n = w._new_regiment(0, sim.GRUNT, 2000.0, 1000.0, 0.0, state=sim.REG_LINE)
    assert w.reg_gauge[n] == 0 and w.rules["orcs"].hold[n] == 0
    u = sim.World(sim.Settings(monsters=0))
    u.step(DT)
    assert "fury" not in u.game_state()


# ------------------------------------------------------------------ compétences
def test_war_cry_heats_every_orc_around(w):
    g = reg(w, sim.GRUNT)
    close, far = add(w, sim.JAVELIN, g, 190), add(w, sim.JAVELIN, g, 260)
    w.reg_gauge[[g, close, far]] = [10.0, 90.0, 0.0]
    assert w.use_ability(0, [g], 0) == 1
    assert [float(w.reg_gauge[r]) for r in (g, close, far)] == [35.0, 100.0, 0.0]
    assert w.fx_out[-1]["ring"] == 200


def test_war_cry_is_refused_when_everyone_is_unleashed(w):
    g = reg(w, sim.GRUNT)
    alone(w, g)
    w.reg_gauge[g] = 100.0
    assert w.use_ability(0, [g], 0) == 0
    assert w.reg_cd[g, 0] == 0 and "maximum" in w.private_out[-1][1]["text"]


def test_howl_speeds_the_wolves_and_holds_their_fury(w):
    r = reg(w, sim.WOLF)
    w.reg_gauge[r] = 70.0
    assert w.use_ability(0, [r], 0) == 1
    assert w.reg_mul[r, 2] == 1.5
    run(w, 14)
    assert w.reg_gauge[r] == pytest.approx(70.0)
    assert w.reg_mul[r, 2] == 1.0
    assert w.game_state()["fury"][r] == 2
    run(w, 2)
    assert w.reg_gauge[r] < 66.0


def test_smash_grows_with_the_step_and_spends_nothing(w):
    r = reg(w, sim.OGRE)
    alone(w, r)
    u = foe(w, r, 60)
    w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
    lost = []
    for v in (0, 25, 100):
        fury(w, r, v)
        w.hp[u], w.reg_cd[r, 0] = 1e6, 0.0
        assert w.use_ability(0, [r], 0) == 1
        lost.append(float(w.spell_dmg[u]))
        w.spell_dmg[u] = 0.0
        assert w.reg_gauge[r] == v
    assert lost[0] > 0
    assert [round(x / lost[0], 2) for x in lost] == [1.0, 1.67, 3.0]
    w.alive[u] = False
    w.reg_cd[r, 0] = 0.0
    assert w.use_ability(0, [r], 0) == 0 and w.reg_cd[r, 0] == 0      # personne à toucher


def test_monsters_killed_by_a_smash_feed_the_fury(w):
    r = reg(w, sim.OGRE)
    alone(w, r)
    w.ks[sim.RAT, [sim.SPEED, sim.DPS]] = 0.0
    for s in range(3):
        foe(w, r, 70, sim.RAT, hp=1.0, side=20.0 * s)
    assert w.use_ability(0, [r], 0) == 1
    run(w, 1.5)
    assert w.kills == 3
    assert w.reg_gauge[r] == pytest.approx(3.0 + orcs.RISE * orcs.FIGHT_MEMORY, abs=0.2)     # tués + coup porté


def test_drumroll_doubles_the_rise_around(w):
    g = reg(w, sim.GRUNT)
    d = add(w, sim.DRUMMER, g, 200)
    alone(w, g, d)
    w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
    foe(w, g, 15)
    run(w, 2)
    before = float(w.reg_gauge[g])
    assert w.use_ability(0, [d], 0) == 1
    run(w, 5)
    assert w.reg_gauge[g] - before == pytest.approx(15.0, abs=0.5)
    assert w.game_state()["fury"][g] == 3
    run(w, 2)
    before = float(w.reg_gauge[g])
    run(w, 2)
    assert w.reg_gauge[g] - before == pytest.approx(3.0, abs=0.3)


def test_drumroll_needs_another_orc_regiment(w):
    g = reg(w, sim.GRUNT)
    d = add(w, sim.DRUMMER, g, 200)
    alone(w, d)
    assert w.use_ability(0, [d], 0) == 0 and w.reg_cd[d, 0] == 0


def test_bloodletting_trades_health_for_a_step(w):
    s, g = reg(w, sim.WARSHAMAN), reg(w, sim.GRUNT)
    alone(w, s, g)
    w.reg_cx[s], w.reg_cy[s] = w.reg_cx[g] - 250, w.reg_cy[g]
    w.reg_gauge[g] = 30.0
    men = np.flatnonzero(w.alive & (w.reg == g))
    w.hp[men[0]] = 5.0
    top = w.ks[sim.GRUNT, sim.HP]
    x, y = float(w.reg_cx[g]) + 60, float(w.reg_cy[g])
    assert w.use_ability(0, [s], 0) == 0                              # il faut un point
    assert w.use_ability(0, [s], 0, x, y) == 1
    assert w.reg_gauge[g] == 60.0
    assert w.hp[men[1]] == pytest.approx(0.85 * top) and w.hp[men[0]] == 1.0
    assert w.fx_out[-1]["target"] == g


def test_bloodletting_refusals_cost_nothing(w):
    s, g = reg(w, sim.WARSHAMAN), reg(w, sim.GRUNT)
    alone(w, s, g)
    x, y = float(w.reg_cx[g]), float(w.reg_cy[g])
    for setup, why in ((lambda: None, "cliquez"),
                       (lambda: w.reg_cx.__setitem__(s, x - 400), "trop loin"),
                       (lambda: w.reg_gauge.__setitem__(g, 100.0), "déjà déchaîné")):
        w.reg_cy[s] = y
        w.reg_cx[s] = x - 250
        setup()
        hp = float(w.hp[w.reg == g].sum())
        assert w.use_ability(0, [s], 0, x + (400 if why == "cliquez" else 0), y) == 0
        assert why in w.private_out[-1][1]["text"]
        assert w.reg_cd[s, 0] == 0 and float(w.hp[w.reg == g].sum()) == hp


def test_ability_messages_and_catalogue(w):
    m = client_msg.validate_python({"t": "ability", "regs": [1], "slot": 0, "x": 100, "y": 200})
    assert (m.x, m.y) == (100, 200)
    hello = w.static_info()
    assert hello["fury"] == {"drummer": sim.DRUMMER, "drum_r": 300.0, "pick_r": 150.0}
    assert hello["abilities"][sim.WARSHAMAN][0]["range"] == 320
    assert KIND_ABILITIES[sim.DRUMMER][0].radius == orcs.DRUM_R


# ------------------------------------------------------------------ IA
def ai_world():
    w = sim.World(sim.Settings(monsters=0, factions=("orcs",) + ("royaume",) * (sim.OWNERS - 1)))
    w.phase, w.wave = sim.PHASE_WAVE, 1
    return w


def test_ai_wolves_go_and_meet_the_horde_once_a_wave_then_come_home():
    w = ai_world()
    r = reg(w, sim.WOLF)
    alone(w, r)
    w.humans = {o: "joueur" for o in range(1, sim.OWNERS)}
    hx, hy = float(w.home_x[r]), float(w.home_y[r])
    w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
    m = foe(w, r, 400)
    w.wave = 1
    far = 0.0
    for _ in range(round(10 / DT)):
        w.phase = sim.PHASE_WAVE
        w.step(DT)
        far = max(far, math.hypot(w.reg_cx[r] - hx, w.reg_cy[r] - hy))
    assert 200 < far <= orcs.SALLY_FAR + 1
    w.alive[m] = False
    for _ in range(round(20 / DT)):
        w.phase = sim.PHASE_WAVE
        w.step(DT)
    assert math.hypot(w.reg_cx[r] - hx, w.reg_cy[r] - hy) < 2.0
    assert not w.ai_lead[r] and w.rules["orcs"].sallied[r] == w.wave


def test_ai_drummers_never_plug_a_breach():
    w = ai_world()
    g = reg(w, sim.GRUNT)
    d = add(w, sim.DRUMMER, g, 150)
    j = reg(w, sim.JAVELIN)
    w._set_home([d])
    w.reg_reserve[d] = sim.POST_RESERVE
    w.reg_state[j] = sim.REG_ROUT
    w._update_ai()
    assert w.reg_cover[d] == -1 and not w.reg_moving[d]


def test_ai_does_not_buy_drummers_in_place_of_shamans():
    w = ai_world()
    h = sim.HALL_OF[sim.WARSHAMAN][0]
    b = np.flatnonzero((w.b_owner == 0) & (w.b_hall == h))
    w.b_tier[b] = 2                                                   # tambours débloqués, chamans non
    assert w._ai_kind(0, sim.WARSHAMAN) == sim.JAVELIN
    assert w._ai_kind(0, sim.DRUMMER) == sim.DRUMMER


def test_ai_bleeds_only_its_own_side():
    w = ai_world()
    s, g = reg(w, sim.WARSHAMAN), reg(w, sim.GRUNT)
    rule = w.rules["orcs"]
    w.reg_cx[s], w.reg_cy[s] = w.reg_cx[g] - 200, w.reg_cy[g]
    rule.calm[g], w.reg_gauge[g] = 0.0, 30.0
    w._contact = w.reg_kind == sim.GRUNT
    a = KIND_ABILITIES[sim.WARSHAMAN][0]
    assert rule.ai_aim(s, a) == (float(w.reg_cx[g]), float(w.reg_cy[g]))
    w.humans[0] = "joueur"
    assert rule.ai_aim(s, a) is False
