"""Armée moderne (23/12/2026, docs/FICHES_FACTIONS.md § 1) : escouades à composition fixe, munitions, ravitaillement,
armes lourdes, tirs par coups, sergent, six compétences, plafond de 14, IA."""
import math

import numpy as np
import pytest

from app import sim
from app.content import squads
from app.content.factions import moderne as mod
from app.content.units import KIND_SIZE, REG_COST, UNITS
from app.models import client_msg

DT = 1.0 / sim.TICK_RATE
MEN = squads.SQUAD_MEN


@pytest.fixture
def w():
    """Commandant 0 moderne ; quatre joueurs (aucune IA ne recrute, les numéros d'unités libérés ne resservent pas)."""
    w = sim.World(sim.Settings(monsters=0, factions=("moderne",) + ("royaume",) * (sim.OWNERS - 1)))
    assert [w.claim_commander(f"joueur {i}") for i in range(4)] == [0, 1, 2, 3]
    return w


def reg(w, kind):
    """Une escouade de ce type au commandant 0, seule de son armée, sur un poste à ~880 px du QG."""
    rs = np.flatnonzero((w.reg_owner == 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)
    cx, cy, f = float(w.reg_cx[rs[0]]), float(w.reg_cy[rs[0]]), float(w.reg_face[rs[0]])
    for r in rs:
        w.alive[w.reg == r] = False
        w._free_regiment(int(r))
    r = w._new_regiment(0, kind, cx, cy, f, state=sim.REG_LINE)
    for s, man in enumerate(squads.men_of(kind)):
        w._spawn(0, man, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r], w.reg_idle[r] = KIND_SIZE[kind], 10.0
    return r


def front(w, r, dist, side=0.0):
    f = float(w.reg_face[r])
    return (float(w.reg_cx[r]) + math.cos(f) * dist - math.sin(f) * side,
            float(w.reg_cy[r]) + math.sin(f) * dist + math.cos(f) * side)


def foe(w, r, dist, side=0.0, kind=sim.ORC, hp=1e6):
    """Monstre immobile (gelé) devant l'escouade."""
    u = w._spawn(1, kind, *front(w, r, dist, side))
    w.hp[u] = hp
    w.freeze_units(np.array([u]), 1e6, 1.0)
    return u


def run(w, secs):
    for _ in range(round(secs * sim.TICK_RATE)):
        w.step(DT)


def kinds_of(w, r):
    return sorted(w.kind[w.alive & (w.reg == r) & (w.team == 0)].tolist())


def kill(w, r, kind, n=99):
    u = np.flatnonzero(w.alive & (w.reg == r) & (w.kind == kind))[:n]
    w.alive[u] = False
    w.reg_alive[r] = (w.alive & (w.reg == r)).sum()


# ------------------------------------------------------------------ escouades
def test_squad_table_is_valid_and_matches_the_sheet():
    assert squads.validate() == []
    sheet = {"rifleman": (220, 45, 10), "smg": (280, 30, 10), "hmg": (320, 35, 8), "sniper": (380, 60, 6),
             "mortar": (450, 40, 8), "tank": (600, 60, 3)}
    for s in squads.SQUADS:
        k = sim.KIND_INDEX[s.lead]
        assert (REG_COST[k], s.fire, KIND_SIZE[k]) == sheet[s.lead], s.lead
    per = {u.id: (u.hp * 40 / u.size, u.dps * 40 / u.size, u.reach) for u in UNITS}
    assert per["sergeant"] == (160, 18, 120) and per["rifleman"] == (150, 22, 220) and per["smg"] == (180, 30, 110)
    assert per["hmg"] == (170, 45, 240) and per["grenadier"] == (150, 25, 170) and per["sniper"] == (120, 80, 480)
    assert per["mortar"] == (120, 32.5, 560) and per["tank"] == (1500, 70, 240)


def test_starting_squads_have_their_specialists_and_no_mixed_penalty(w):
    mine = np.flatnonzero((w.reg_owner == 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)
    assert len(mine) == 6
    for r in mine:
        assert kinds_of(w, r) == sorted(MEN[int(w.reg_kind[r])])
        assert not w.reg_mixed[r] and w.reg_max_morale[r] == 100 and w.reg_turn[r] == sim.TURN_RATE
    d = np.hypot(np.subtract.outer(w.reg_cx[mine], w.reg_cx[mine]), np.subtract.outer(w.reg_cy[mine], w.reg_cy[mine]))
    assert d[np.triu_indices(6, 1)].min() > 60                     # quatre devant, deux derrière, pas empilées


def test_recruits_come_out_as_a_full_squad(w):
    w.gold[0] = 1000
    assert w.recruit(0, sim.RIFLEMAN) and w.gold[0] == 1000 - 220
    before = set(np.flatnonzero(w.reg_state != sim.REG_EMPTY).tolist())
    run(w, sim.REG_TIME + 3)
    new = [r for r in np.flatnonzero(w.reg_state == sim.REG_LINE).tolist() if r not in before]
    assert len(new) == 1 and kinds_of(w, new[0]) == sorted(MEN[sim.RIFLEMAN]) and w.reg_gauge[new[0]] == 100
    assert not w.recruit(0, sim.PISTOL) and not w.recruit(0, sim.SERGEANT)       # plus de pistoliers ; pas une escouade


def test_reinforce_replaces_the_dead_specialists(w):
    r = reg(w, sim.RIFLEMAN)
    kill(w, r, sim.SERGEANT)
    kill(w, r, sim.GRENADIER, 1)
    w.gold[0] = 1000
    assert w.reinforce(0, [r]) == 3 and w.gold[0] == pytest.approx(1000 - 3 * 22)
    assert sorted(w.reg_todo[r]) == sorted([sim.SERGEANT, sim.SERGEANT, sim.GRENADIER])
    run(w, 20)
    assert kinds_of(w, r) == sorted(MEN[sim.RIFLEMAN])


def test_reform_rebuilds_the_squad_that_fits_best(w):
    w.depot[0] = 0
    for k, n in ((sim.SMG, 5), (sim.SERGEANT, 1), (sim.RIFLEMAN, 2), (sim.TANK, 1)):
        w.depot[0, k] = n
    reg(w, sim.TANK)
    assert w.form(0)
    r = int(w.forming[0])
    assert w.reg_kind[r] == sim.SMG and not w.reg_mixed[r] and w.reg_cap[r] == 10
    assert sorted(w.reg_todo[r]) == sorted([sim.SMG] * 5 + [sim.SERGEANT])
    assert w.depot[0, sim.RIFLEMAN] == 2 and w.depot[0, sim.TANK] == 1 and w.depot[0, sim.SMG] == 0


def test_cap_is_14_for_this_faction_only(w):
    assert w.max_regs(0) == 14 and w.max_regs(1) == 10
    w.gold[:] = 1e6
    for o, k, n in ((0, sim.RIFLEMAN, 14), (1, sim.SWORD, 10)):
        while w.recruit(o, k):
            pass
        for b in range(4):
            while w.recruit(o, FACTION_T1[o][b % 2]):
                pass
        assert w._used_regs(o) + w.queued(o) == n or w.queued(o) >= sim.QUEUE_MAX
    assert 4 * 14 + sim.OWNERS <= sim.MAX_REGS
    assert w.static_info()["max_regs"]["moderne"] == 14 and w.static_info()["max_regs"]["royaume"] == 10


FACTION_T1 = {0: (sim.SNIPER, sim.RIFLEMAN), 1: (sim.SPEAR, sim.ARCHER)}


# ------------------------------------------------------------------ munitions
@pytest.mark.parametrize("kind", list(MEN))
def test_a_full_load_lasts_as_long_as_the_sheet_says(w, kind):
    r = reg(w, kind)
    for i in range(-3, 4):                                 # tout le monde a une cible à portée
        foe(w, r, 300 if kind == sim.MORTAR else 100, 20 * i)
    run(w, 10)
    spent = 100 - float(w.reg_gauge[r])
    settle = 5.0 if kind == sim.MORTAR else 1.0
    assert 100 / squads.SQUAD_OF[kind].fire * (10 - settle) <= spent <= 100 / squads.SQUAD_OF[kind].fire * 10.3


def test_ammo_is_only_spent_by_shooting_and_empty_means_mute(w):
    r = reg(w, sim.RIFLEMAN)
    run(w, 3)
    assert w.reg_gauge[r] == 100
    m = foe(w, r, 100)
    w.rules["moderne"].auto[r] = False
    w.reg_gauge[r] = 0
    run(w, 3)
    assert w.hp[m] == 1e6 and w.reg_gauge[r] == 0 and w.reg_state[r] == sim.REG_LINE
    w.reg_gauge[r] = 50
    run(w, 1)
    assert w.hp[m] < 1e6


def test_sergeant_saves_ammo_and_morale(w):
    def spent(alive):
        r = reg(w, sim.SMG)
        foe(w, r, 60)
        if not alive:
            kill(w, r, sim.SERGEANT)
        run(w, 4)
        f = float(w.f_morale[r])
        w.alive[w.team == 1] = False
        return 100 - float(w.reg_gauge[r]), f
    with_him, morale = spent(True)
    without, morale2 = spent(False)
    assert without / with_him == pytest.approx(1.25, rel=0.03) and morale == 0.7 and morale2 == 1.0


def test_refill_needs_a_depot_and_a_halt(w):
    r = reg(w, sim.RIFLEMAN)
    w.reg_gauge[r] = 10
    run(w, 2)
    assert w.reg_gauge[r] == 10                            # loin de tout
    b = int(np.flatnonzero((w.b_owner == 0) & (w.b_type == sim.BARRACKS))[0])
    w.b_x[b], w.b_y[b] = front(w, r, -200)                 # une caserne moderne à portée
    w.b_version += 1
    run(w, 4)
    assert w.reg_gauge[r] == pytest.approx(60, abs=1)      # 0 -> 100 en 8 s
    w.b_prog[b] = 0.5                                      # chantier : pas un dépôt
    w.b_version += 1
    run(w, 1)
    assert w.reg_gauge[r] == pytest.approx(60, abs=1.5)


# ------------------------------------------------------------------ ravitaillement
def test_supply_goes_fills_and_comes_back_to_its_post(w):
    r = reg(w, sim.RIFLEMAN)
    rule = w.rules["moderne"]
    post = float(w.reg_cx[r]), float(w.reg_cy[r]), float(w.reg_face[r])
    w.reg_gauge[r] = 40
    assert w.supply(1, [r]) == 0 and w.supply(0, [r]) == 1 and w.reg_away[r]
    seen = set()
    for _ in range(90 * sim.TICK_RATE):
        w.step(DT)
        seen.add(int(rule.trip[r]))
        if rule.trip[r] == mod.FILLING:
            assert math.hypot(w.reg_cx[r] - w.bx, w.reg_cy[r] - w.by) < 900
        if rule.trip[r] == mod.IDLE:
            break
    assert seen == {0, 1, 2, 3} and w.reg_gauge[r] == 100 and not w.reg_away[r]
    assert math.hypot(w.reg_cx[r] - post[0], w.reg_cy[r] - post[1]) < 2
    assert abs(w.reg_face[r] - post[2]) < 1e-6


def test_a_dry_squad_leaves_alone_unless_auto_is_off(w):
    r = reg(w, sim.RIFLEMAN)
    w.supply(0, [r], auto=False)
    w.reg_gauge[r] = 0
    run(w, 1)
    assert w.rules["moderne"].trip[r] == mod.IDLE and w.game_state()["supply"][r] == [0, 0]
    w.supply(0, [r], auto=True)
    run(w, 0.2)
    assert w.rules["moderne"].trip[r] == mod.GOING and w.game_state()["supply"][r] == [1, 1]


def test_a_player_order_cancels_the_trip(w):
    r = reg(w, sim.RIFLEMAN)
    rule = w.rules["moderne"]
    w.reg_gauge[r] = 0
    run(w, 1)
    assert rule.trip[r] == mod.GOING
    w.order_stop(0, [r])
    run(w, 2)
    assert rule.trip[r] == mod.IDLE and not w.reg_away[r]          # arrêté exprès : il ne repart pas tout seul
    x, y = front(w, r, 60)
    w.order_line(0, [r], x, y, x, y)
    run(w, 0.5)
    assert rule.trip[r] == mod.IDLE and w.reg_moving[r]
    assert w.supply(0, [r]) == 1 and rule.trip[r] == mod.GOING      # le bouton, lui, marche toujours


def test_queued_orders_wait_for_the_return(w):
    r = reg(w, sim.RIFLEMAN)
    w.reg_gauge[r] = 0
    run(w, 1)
    x, y = front(w, r, 300)
    w.order_line(0, [r], x, y, x, y, queue=True)
    run(w, 1)
    rule = w.rules["moderne"]
    assert rule.trip[r] == mod.GOING and len(rule.later[r]) == 1 and not w.reg_queue[r]


def test_several_squads_do_not_pile_up_at_the_depot(w):
    rs = np.flatnonzero((w.reg_owner == 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero).tolist()
    w.reg_gauge[rs] = 20
    assert w.supply(0, rs) == 6
    d = np.hypot(np.subtract.outer(w.reg_tx[rs], w.reg_tx[rs]), np.subtract.outer(w.reg_ty[rs], w.reg_ty[rs]))
    assert d[np.triu_indices(len(rs), 1)].min() >= 80


def test_supply_message():
    m = client_msg.validate_json('{"t":"supply","regs":[3],"auto":false}')
    assert m.regs == [3] and m.auto is False
    assert client_msg.validate_json('{"t":"supply","regs":[3]}').auto is None


# ------------------------------------------------------------------ caisses
def wave(w):
    """Vague en cours, sans monstre ni fin : la réserve ne se remplit plus toute seule que lentement."""
    w._update_waves = lambda *a: None
    w.phase = sim.PHASE_WAVE
    return w.rules["moderne"]


def park(w, r, side):
    """Pose l'escouade à l'arrêt près du château."""
    x, y = w.bx + side, w.by - 200
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.x[men] += x - w.reg_cx[r]
    w.y[men] += y - w.reg_cy[r]
    w.reg_cx[r], w.reg_cy[r] = w.reg_tx[r], w.reg_ty[r] = x, y


def test_a_refill_costs_crates_by_type(w):
    rule = wave(w)
    for kind, load in ((sim.RIFLEMAN, 1), (sim.SNIPER, 2), (sim.TANK, 2), (sim.MORTAR, 3)):
        r = reg(w, kind)
        park(w, r, 0)
        w.reg_gauge[r], rule.crates[0] = 0, 10
        run(w, 8.2)
        assert w.reg_gauge[r] == 100 and rule.crates[0] == pytest.approx(10 - load + 0.82, abs=0.05)


def test_firing_from_the_depot_empties_the_stock(w):
    rule = wave(w)
    r = reg(w, sim.MORTAR)
    park(w, r, 0)
    w.reg_idle[r] = 10
    for i in range(-3, 4):
        foe(w, r, 300, 20 * i)
    rule.crates[0] = 3
    w.gold[0] = 0
    run(w, 40)
    assert w.reg_gauge[r] > 95 and rule.crates[0] < 4.2       # servie sous le feu, sans attendre...
    rule.crates[0], w.reg_gauge[r] = 0, 5
    run(w, 40)
    assert w.reg_gauge[r] < 60                                # ... mais réserve vide = à court


def test_first_come_first_served(w):
    rule = wave(w)
    a = reg(w, sim.RIFLEMAN)
    b = w._new_regiment(0, sim.RIFLEMAN, w.bx, w.by - 200, 0.0, state=sim.REG_LINE)
    for s, man in enumerate(squads.men_of(sim.RIFLEMAN)):
        w._spawn(0, man, *w._slot_pos(b, s), reg=b, slot=s)
    w.reg_alive[b] = 10
    rule.crates[0] = 0
    w.reg_gauge[[a, b]] = 10
    run(w, 0.2)
    park(w, a, 150)
    run(w, 0.2)
    rule.crates[0] = 0.5
    run(w, 4)
    assert w.reg_gauge[b] > 55 and w.reg_gauge[a] < 15      # la première arrivée a tout pris


def test_stock_is_full_in_pauses_and_grows_with_halls(w):
    rule = wave(w)
    halls = int(((w.b_owner == 0) & (w.b_type == sim.BARRACKS)).sum())
    assert halls == 2 and rule.cap(0) == 30
    rule.crates[0] = 2
    run(w, 10)
    assert rule.crates[0] == pytest.approx(3, abs=0.02)
    w.phase = sim.PHASE_PAUSE
    run(w, 0.1)
    assert rule.crates[0] == 30 and w.player_state(0)["crates"] == {"n": 30.0, "cap": 30, "eta": 0}
    assert w.player_state(1)["crates"] is None


def test_delivery_is_paid_once_and_may_exceed_the_cap(w):
    rule = wave(w)
    rule.crates[0], w.gold[0] = 29.0, 200
    assert w.order_ammo(0) and w.gold[0] == 200                        # trop pauvre
    w.gold[0] = 600
    assert w.order_ammo(0) is None and w.gold[0] == 350
    assert w.order_ammo(0) and w.gold[0] == 350                        # déjà une en route
    run(w, 14)
    assert rule.crates[0] <= 30 and w.player_state(0)["crates"]["eta"] == 1
    run(w, 1.2)
    assert rule.crates[0] == pytest.approx(40, abs=0.2)
    assert w.order_ammo(1)                                             # pas l'armée moderne
    assert client_msg.validate_json('{"t":"ammo"}').t == "ammo"


def test_a_squad_does_not_wait_forever_at_an_empty_depot(w):
    rule = wave(w)
    r = reg(w, sim.RIFLEMAN)
    park(w, r, 0)
    w.reg_gauge[r], rule.crates[0] = 5, 0.0
    assert w.supply(0, [r]) == 1
    run(w, 2)
    assert rule.trip[r] == mod.FILLING
    w.reg_gauge[r], rule.crates[0] = 40, 0.0
    run(w, 0.2)
    assert rule.trip[r] in (mod.IDLE, mod.BACK)


def test_ai_buys_a_delivery_when_low_and_rich():
    w = sim.World(sim.Settings(monsters=0, factions=("moderne",) * 4))
    rule = wave(w)
    rule.crates[:] = 2
    w.gold[:] = [700, 500, 0, 700]
    rule.ai(np.ones(len(w.reg_state), dtype=bool))
    assert (rule.coming > 0).tolist() == [True, False, False, True]


def test_mortars_need_five_seconds_to_set_up(w):
    r = reg(w, sim.MORTAR)
    for i in range(-2, 3):
        foe(w, r, 400, 12 * i)
    w.reg_idle[r] = 0
    w.fx_out.clear()
    run(w, 1)
    assert w.game_state()["setup"] == {r: 4} and cast(w, r, *front(w, r, 400)) == 0
    run(w, 3.8)
    assert not [f for f in w.fx_out if f["spell"] == "modern_shell"]
    run(w, 5)
    assert [f for f in w.fx_out if f["spell"] == "modern_shell"] and "setup" not in w.game_state()


# ------------------------------------------------------------------ armes
def test_heavy_weapons_wait_until_they_are_set(w):
    r = reg(w, sim.HMG)
    for i in range(-3, 4):
        foe(w, r, 200, 10 * i)
    w.reg_idle[r] = 0.0
    mg = np.flatnonzero(w.alive & (w.reg == r) & (w.kind == sim.HMG))
    rifle = np.flatnonzero(w.alive & (w.reg == r) & (w.kind == sim.RIFLEMAN))
    run(w, 0.8)
    assert (w.anim[mg] != sim.ANIM_ATTACK).all() and (w.anim[rifle] == sim.ANIM_ATTACK).all()
    run(w, 0.5)
    assert (w.anim[mg] == sim.ANIM_ATTACK).all()


def test_smg_shoots_while_running_but_not_the_machine_gun(w):
    for kind, hurt in ((sim.SMG, True), (sim.SNIPER, False)):
        r = reg(w, kind)
        m = foe(w, r, 100)
        x, y = front(w, r, 40, 200)
        w.order_line(0, [r], x, y, x, y)
        run(w, 1.5)
        assert w.reg_moving[r] and (w.hp[m] < 1e6) == hurt
        w.alive[w.team == 1] = False


def test_snipers_share_the_strongest_and_hit_by_whole_shots(w):
    r = reg(w, sim.SNIPER)
    troll, weak = foe(w, r, 300, kind=sim.TROLL, hp=5000), foe(w, r, 80, kind=sim.RAT, hp=18)
    run(w, 6)
    lost = 5000 - w.hp[troll]
    assert lost >= 280 * 6 and lost / 280 == pytest.approx(round(lost / 280)) and w.hp[weak] == 18
    w.alive[troll] = False
    run(w, 6)
    assert not w.alive[weak]


def test_mortar_shell_lands_later_and_not_on_flyers_or_close_ones(w):
    r = reg(w, sim.MORTAR)
    near, bat = foe(w, r, 235, 0), foe(w, r, 400, 0, kind=sim.BAT)     # 235 px : trop près pour un mortier, les
    pack = [foe(w, r, 400, 12 * i) for i in range(-2, 3)]              # fusiliers (220 px) ne l'atteignent pas non plus
    rule = w.rules["moderne"]
    for _ in range(8 * sim.TICK_RATE):
        w.step(DT)
        if rule.shells:
            break
    assert all(w.hp[u] == 1e6 for u in pack)
    fx = [f for f in w.fx_out if f["spell"] == "modern_shell"]
    assert fx and fx[0]["dur"] == 1.5 and len(fx[0]["pts"][0]) == 4
    run(w, 1.4)
    assert all(w.hp[u] == 1e6 for u in pack)
    run(w, 6)
    assert sum(w.hp[u] < 1e6 for u in pack) >= 4 and w.hp[bat] == 1e6 and w.hp[near] == 1e6
    lost = 1e6 - w.hp[pack[2]]
    assert lost / 130 == pytest.approx(round(lost / 130), abs=1e-3)


def test_a_shell_pays_its_commander(w):
    r = reg(w, sim.MORTAR)
    for i in range(-2, 3):
        foe(w, r, 400, 12 * i, hp=100)
    g = w.gold[0]
    run(w, 10)
    assert w.gold[0] >= g + 5 * 5 - 1e-6


# ------------------------------------------------------------------ compétences
def cast(w, r, *at):
    return w.use_ability(0, [r], 0, *at)


def test_no_ammo_no_ability_and_the_player_is_told(w):
    r = reg(w, sim.SMG)
    w.reg_gauge[r] = 10
    w.private_out.clear()
    assert cast(w, r) == 0 and w.reg_cd[r, 0] == 0 and w.reg_gauge[r] == 10
    assert "munitions" in w.private_out[-1][1]["text"]


def test_grenades_hit_the_zone_after_their_flight(w):
    r = reg(w, sim.RIFLEMAN)
    a, b = foe(w, r, 280, 0), foe(w, r, 280, 130)
    x, y = front(w, r, 280)
    assert cast(w, r, *front(w, r, 100)) == 0 and w.reg_gauge[r] == 100          # personne dans la zone
    assert cast(w, r, x, y) == 1 and w.reg_gauge[r] == 85
    run(w, 0.4)
    assert w.hp[a] == 1e6
    run(w, 0.3)
    assert 1e6 - w.hp[a] == pytest.approx(180) and w.hp[b] == 1e6


def test_sweep_doubles_damage_and_speeds_up(w):
    r = reg(w, sim.SMG)
    assert cast(w, r) == 1 and w.reg_gauge[r] == 80
    assert w.reg_mul[r].tolist() == [2.0, 1.0, 1.3] and w.reg_buff[r] == 4


def test_barrage_slows_what_is_in_front_only_while_halted(w):
    r = reg(w, sim.HMG)
    w.alive[w.team == 1] = False
    assert cast(w, r) == 0                                         # personne devant
    a, back = foe(w, r, 200), foe(w, r, -100)
    w.ice_t[[a, back]], w.slow[[a, back]] = 0.0, 1.0
    assert cast(w, r) == 1 and w.reg_gauge[r] == 75
    run(w, 1)
    assert w.slow[a] == 0.5 and w.slow[back] == 1.0
    x, y = front(w, r, 30)
    w.order_line(0, [r], x, y, x, y)
    run(w, 1)
    assert w.slow[a] == 1.0


def test_priority_target_is_one_triple_shot_each(w):
    r = reg(w, sim.SNIPER)
    boss = foe(w, r, 300, kind=sim.TROLL, hp=1e5)
    w.shot_t[:] = 0
    assert cast(w, r) == 1 and w.reg_gauge[r] == 80
    w.step(DT)
    assert 1e5 - w.hp[boss] == pytest.approx(6 * 3 * 280)


def test_shelling_drops_eight_shells(w):
    r = reg(w, sim.MORTAR)
    assert cast(w, r, *front(w, r, 200)) == 0                       # trop près
    assert w.reg_gauge[r] == 100
    m = [foe(w, r, 500, 25 * i) for i in range(-3, 4)]
    w.fx_out.clear()
    assert cast(w, r, *front(w, r, 500)) == 1 and w.reg_gauge[r] == 70
    w.reg_gauge[r] = 0                                             # plus de tirs ordinaires : on ne compte que les 8
    w.rules["moderne"].auto[r] = False
    run(w, 6)
    assert sum(len(f["pts"]) for f in w.fx_out if f["spell"] == "modern_shell") == 8
    assert all(w.hp[u] < 1e6 for u in m)


def test_breakthrough_crushes_small_ones_and_pushes_the_big(w):
    r = reg(w, sim.TANK)
    x0, y0 = float(w.reg_cx[r]), float(w.reg_cy[r])
    rats = [foe(w, r, 120, 25 * i, kind=sim.RAT, hp=60) for i in range(-1, 2)]
    orc = foe(w, r, 150, 0)
    w.ice_t[orc], w.slow[orc] = 0.0, 1.0
    assert cast(w, r) == 1 and w.reg_gauge[r] > 99
    run(w, 3)
    assert not w.alive[rats].any() and w.alive[orc] and w.hp[orc] < 1e6 - 100
    assert math.hypot(w.reg_cx[r] - x0, w.reg_cy[r] - y0) == pytest.approx(250, abs=17)
    assert not w.rules["moderne"].percee and w.f_speed[r] == 1.0


# ------------------------------------------------------------------ IA et coût
def test_ai_sends_at_most_a_third_away(w):
    w = sim.World(sim.Settings(monsters=0, factions=("moderne",) * 4))
    rs = np.flatnonzero((w.reg_owner == 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)
    w.phase = sim.PHASE_WAVE
    w.reg_gauge[rs] = np.linspace(0, 30, len(rs))
    rule = w.rules["moderne"]
    worst = 0
    for _ in range(120 * sim.TICK_RATE):
        w.step(DT)
        worst = max(worst, int((rule.trip[rs] > 0).sum()))
    assert worst == len(rs) // 3 and (w.reg_gauge[rs] > 90).all() and not rule.trip[rs].any()
    assert (np.hypot(w.reg_cx[rs] - w.home_x[rs], w.reg_cy[rs] - w.home_y[rs]) < 5).all()      # tous rentrés


def test_ai_uses_its_abilities_in_a_wave():
    w = sim.World(sim.Settings(monsters=0, factions=("moderne",) * 4))
    r = int(np.flatnonzero((w.reg_kind == sim.RIFLEMAN) & (w.reg_owner == 0))[0])
    w.phase = sim.PHASE_WAVE
    for i in range(12):
        foe(w, r, 200, 6 * i - 36)
    w._ai_abilities(np.arange(len(w.reg_state)) == r)
    assert w.reg_cd[r, 0] > 0 and w.reg_gauge[r] == 85


def test_nothing_happens_without_the_faction():
    w = sim.World(sim.Settings(monsters=0))
    run(w, 1)
    assert "supply" not in w.game_state() and not w.rules["moderne"].shells and (w.f_fire == 1).all()
