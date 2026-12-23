"""Empire du Soleil (23/12/2026, docs/FICHES_FACTIONS.md § 2) : tension, risque et révolte, Discours, Répression,
Volée de pilums, Trait perforant."""
import math

import numpy as np
import pytest

from app import sim
from app.content.factions import empire as emp
from app.content.units import GOLD_BY_KIND, IS_MONSTER, KIND_SIZE, UNITS, XP_BY_KIND
from tests.test_sim import Client

DT = 1.0 / sim.TICK_RATE


@pytest.fixture
def w():
    """Commandant 0 impérial, tenu par un joueur ; ni horde ni héros."""
    w = sim.World(sim.Settings(monsters=0, factions=("empire",) + ("royaume",) * (sim.OWNERS - 1)))
    assert w.claim_commander("joueur") == 0
    return w


@pytest.fixture
def rule(w):
    return w.rules["empire"]


def reg(w, kind, owner=0):
    r = np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == owner) & (w.reg_state == sim.REG_LINE))
    if len(r):
        return int(r[0])
    old = reg(w, sim.PRAETORIAN)                          # prend la place des prétoriens
    cx, cy, f = float(w.reg_cx[old]), float(w.reg_cy[old]), float(w.reg_face[old])
    w.alive[w.reg == old] = False
    w._free_regiment(old)
    n = w._new_regiment(0, kind, cx, cy, f, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[kind])):
        w._spawn(0, kind, *w._slot_pos(n, s), reg=n, slot=s)
    w.reg_alive[n] = KIND_SIZE[kind]
    return n


def alone(w, *keep):
    """Ne garde que ces régiments au commandant 0."""
    for r in np.flatnonzero((w.reg_owner == 0) & (w.reg_state != sim.REG_EMPTY) & ~w.reg_hero):
        if r not in keep:
            w.alive[w.reg == r] = False
            w._free_regiment(int(r))


def put(w, r, x, y):
    """Déplace un régiment d'un coup, soldats compris."""
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.x[men] += x - w.reg_cx[r]
    w.y[men] += y - w.reg_cy[r]
    w.reg_cx[r] = w.reg_tx[r] = x
    w.reg_cy[r] = w.reg_ty[r] = y


def pair(w, support, kind=sim.LEGIONARY):
    """Un régiment et, 90 px derrière lui, un régiment de soutien ; personne d'autre."""
    r, s = reg(w, kind), reg(w, support)
    alone(w, r, s)
    f = float(w.reg_face[r])
    put(w, s, float(w.reg_cx[r]) - 90 * math.cos(f), float(w.reg_cy[r]) - 90 * math.sin(f))
    return r, s


def foe(w, r, dist, side=0.0, kind=sim.ORC, hp=1e6):
    f = float(w.reg_face[r])
    u = w._spawn(1, kind, float(w.reg_cx[r]) + math.cos(f) * dist - math.sin(f) * side,
                 float(w.reg_cy[r]) + math.sin(f) * dist + math.cos(f) * side)
    w.hp[u] = hp
    return u


class Dice:
    """Tirage de risque forcé (le reste des tirages reste normal)."""

    def __init__(self, value):
        self.value, self.rng = value, np.random.default_rng(1)

    def random(self):
        return self.value

    def choice(self, *a, **k):
        return self.rng.choice(*a, **k)


def cast(w, r, x=None, y=None):
    """Lance la compétence de ce régiment, recharge remise à zéro. Vrai si elle est partie."""
    w.reg_cd[r] = 0.0
    done = w.use_ability(0, [r], 0) if x is None else w.use_ability(0, [r], 0, x, y)
    return done == 1


# ------------------------------------------------------------------ armée et bâtiments
def test_the_start_army_has_criers_and_commissars_close_behind_the_line(w):
    kinds = [int(w.reg_kind[r]) for r in range(sim.REGS_PER_OWNER)]
    assert sim.CRIER in kinds and sim.COMMISSAR in kinds and sim.CATAPHRACT not in kinds
    d = {int(w.reg_kind[r]): math.hypot(w.reg_cx[r] - w.bx, w.reg_cy[r] - w.by) for r in range(sim.REGS_PER_OWNER)}
    assert d[sim.AUXILIARY] < d[sim.CRIER] < d[sim.LEGIONARY]
    line = [r for r in range(sim.REGS_PER_OWNER) if w.reg_kind[r] in (sim.LEGIONARY, sim.PRAETORIAN)]
    crier = reg(w, sim.CRIER)                              # un Discours porte vraiment jusqu'à la ligne
    assert any(r in w.rules["empire"]._near(crier, emp.SPEECH_R) for r in line)


def test_cataphracts_left_the_roster(w):
    assert sim.CATAPHRACT not in sim.FACTIONS["empire"]["roster"] and sim.CATAPHRACT not in sim.HALL_OF


# ------------------------------------------------------------------ tension et risque
@pytest.mark.parametrize("tension, chance", [(0, 0), (40, 0), (60, 0.12), (70, 0.175), (80, 0.23), (100, 0.35)])
def test_risk_follows_the_sheet(tension, chance):
    assert emp.risk(tension) == pytest.approx(chance)


def test_tension_falls_only_out_of_combat(w, rule):
    r = reg(w, sim.LEGIONARY)
    w.reg_gauge[r] = 50.0
    for _ in range(int(4 / DT)):
        w.step(DT)
    assert w.reg_gauge[r] == 50.0                          # pas encore 5 s de calme
    for _ in range(int(3 / DT)):
        w.step(DT)
    assert w.reg_gauge[r] == pytest.approx(46.0, abs=0.3)  # 2 par seconde ensuite
    foe(w, r, 20)
    for _ in range(int(1 / DT)):
        w.step(DT)
    held = float(w.reg_gauge[r])
    for _ in range(int(3 / DT)):
        w.step(DT)
    assert w.reg_gauge[r] == held                          # au combat : elle ne retombe pas


# ------------------------------------------------------------------ Discours
def test_discourse_boosts_neighbours_and_raises_their_tension(w, rule):
    r, crier = pair(w, sim.CRIER)
    rule.rng = Dice(0.99)
    w.reg_morale[r] = 40.0
    assert cast(w, crier)
    w._update_factions(DT)
    assert w.f_atk[r] == pytest.approx(emp.SPEECH_ATK) and w.f_speed[r] == pytest.approx(emp.SPEECH_SPEED)
    assert w.f_atk[crier] == 1.0
    assert w.reg_morale[r] == 55.0 and w.reg_gauge[r] == emp.SPEECH_TENSION
    assert w.buffs_state()[r][:3] == [emp.SPEECH_ATK, 1.0, emp.SPEECH_SPEED]      # le halo se voit
    assert cast(w, crier)                                  # un second ne se cumule pas
    w._update_factions(DT)
    assert w.f_atk[r] == pytest.approx(emp.SPEECH_ATK)
    for _ in range(int(emp.SPEECH_TIME / DT) + 1):
        w._update_factions(DT)
    assert w.f_atk[r] == 1.0 and r not in w.buffs_state()


def test_discourse_leaves_other_commanders_alone_and_refuses_an_empty_square(w, rule):
    r, crier = pair(w, sim.CRIER)
    other = int(np.flatnonzero((w.reg_owner == 1) & (w.reg_state == sim.REG_LINE))[0])
    put(w, other, float(w.reg_cx[crier]) + 30, float(w.reg_cy[crier]))
    assert cast(w, crier)
    assert (other, "discourse") not in w.aids
    alone(w, crier)
    w.private_out.clear()
    assert not cast(w, crier)
    assert w.reg_cd[crier, 0] == 0.0                       # refusé : rien de dépensé, et le joueur sait pourquoi
    assert any("aucun de vos régiments" in str(m) for m in w.private_out)


def test_loyal_regiments_never_get_tense(w, rule):
    r, crier = pair(w, sim.CRIER, sim.PRAETORIAN)
    rule.rng = Dice(0.0)                                   # le pire tirage
    for _ in range(8):
        assert cast(w, crier)
    assert w.reg_gauge[r] == 0.0 and rule.revolt[r] == 0.0


# ------------------------------------------------------------------ Répression
def test_repression_kills_a_tenth_and_forbids_rout_for_ten_seconds(w, rule):
    r, com = pair(w, sim.COMMISSAR)
    rule.rng = Dice(0.99)
    n = int(w.reg_alive[r])
    w.reg_morale[r] = 5.0
    assert cast(w, com, float(w.reg_cx[r]), float(w.reg_cy[r]))
    assert w.reg_alive[r] == n - round(n * 0.1) == int((w.alive & (w.reg == r)).sum())
    assert w.reg_morale[r] == w.reg_max_morale[r] and w.reg_gauge[r] == emp.REPRESS_TENSION
    for _ in range(int(9 / DT)):
        w.reg_morale[r] = -50.0
        w.step(DT)
        assert w.reg_state[r] == sim.REG_LINE
    for _ in range(int(2 / DT)):
        w.reg_morale[r] = -50.0
        w.step(DT)
    assert w.reg_state[r] != sim.REG_LINE                  # les 10 s passées, il peut de nouveau se débander


def test_repression_needs_a_target_in_reach(w, rule):
    r, com = pair(w, sim.COMMISSAR)
    f = float(w.reg_face[r])
    put(w, com, float(w.reg_cx[r]) - 400 * math.cos(f), float(w.reg_cy[r]) - 400 * math.sin(f))
    n = int(w.reg_alive[r])
    assert not cast(w, com, float(w.reg_cx[r]), float(w.reg_cy[r]))
    assert w.reg_alive[r] == n and w.reg_cd[com, 0] == 0.0


def test_commissars_steady_their_neighbours_once(w, rule):
    r, com = pair(w, sim.COMMISSAR)
    w._update_factions(DT)
    assert w.f_morale[r] == pytest.approx(emp.AURA_MORALE) and w.f_morale[com] == 1.0
    f = float(w.reg_face[r])
    put(w, com, float(w.reg_cx[r]) - 260 * math.cos(f), float(w.reg_cy[r]) - 260 * math.sin(f))
    w._update_factions(DT)
    assert w.f_morale[r] == 1.0


# ------------------------------------------------------------------ révolte
def start_revolt(w, rule, r):
    rule.rng = Dice(0.0)
    w.reg_gauge[r] = 60.0
    rule._press(r, emp.SPEECH_TENSION)
    assert rule.revolt[r] == emp.REVOLT_DELAY


def test_a_revolt_is_announced_then_the_men_join_the_horde(w, rule):
    r = reg(w, sim.LEGIONARY)
    start_revolt(w, rule, r)
    assert [m["stage"] for m in w.fx_out if m["t"] == "revolt"] == ["warn"]
    assert w.game_state()["revolt"] == {r: 3.0}
    men = np.flatnonzero(w.alive & (w.reg == r))
    for _ in range(int(2.8 / DT)):
        w.step(DT)
    assert w.reg_state[r] == sim.REG_LINE                  # encore 0,2 s pour l'écraser
    for _ in range(int(0.4 / DT)):
        w.step(DT)
    assert w.reg_state[r] == sim.REG_EMPTY                 # place libérée
    assert (w.team[men] == 1).all() and (w.reg[men] == -1).all() and (w.kind[men] == sim.LEGIONARY).all()
    assert [m["stage"] for m in w.fx_out if m["t"] == "revolt"] == ["warn", "done"]
    assert sim.LEGIONARY not in w.game_state()["present"]  # le bestiaire ne les compte pas


def test_no_revolt_under_forty(w, rule):
    r = reg(w, sim.LEGIONARY)
    rule.rng = Dice(0.0)
    rule._press(r, 20)
    rule._press(r, 20)
    assert w.reg_gauge[r] == 40.0 and rule.revolt[r] == 0.0


def test_repression_crushes_an_announced_revolt_for_a_fifth_of_the_men(w, rule):
    r, com = pair(w, sim.COMMISSAR)
    start_revolt(w, rule, r)
    n = int(w.reg_alive[r])
    assert cast(w, com, float(w.reg_cx[r]), float(w.reg_cy[r]))   # au pire tirage, elle ne reprend pas
    assert rule.revolt[r] == 0.0 and w.reg_alive[r] == n - round(n * 0.2)
    for _ in range(int(4 / DT)):
        w.step(DT)
    assert w.reg_state[r] == sim.REG_LINE


def test_rebels_have_soldier_stats_attack_their_old_army_and_pay_nothing(w, rule):
    assert not GOLD_BY_KIND[emp.TENSE].any() and not XP_BY_KIND[emp.TENSE].any()
    r, loyal = reg(w, sim.LEGIONARY), reg(w, sim.PRAETORIAN)
    alone(w, r, loyal)
    f = float(w.reg_face[loyal])
    put(w, r, float(w.reg_cx[loyal]) + 60 * math.cos(f), float(w.reg_cy[loyal]) + 60 * math.sin(f))
    men = np.flatnonzero(w.alive & (w.reg == r))
    hp = w.hp[men].copy()
    rule._betray(r)
    assert (w.hp[men] == hp).all()                         # PV de soldat, tels qu'ils étaient
    before = float(w.hp[w.alive & (w.reg == loyal)].sum())
    gold = float(w.gold[0])
    for _ in range(int(20 / DT)):
        w.step(DT)
        if not w.alive[men].all():
            break
    assert w.hp[w.alive & (w.reg == loyal)].sum() < before
    fallen = int((~w.alive[men]).sum())
    assert fallen > 0 and w.gold[0] == pytest.approx(gold)
    assert sim.BONUS[sim.PRAETORIAN, sim.LEGIONARY] == 1.5


def test_a_rebel_in_the_hq_costs_one_point(w, rule):
    r = reg(w, sim.LEGIONARY)
    rule._betray(r)
    men = np.flatnonzero(w.alive & (w.team == 1))
    w.alive[men[1:]] = False
    assert UNITS[sim.LEGIONARY].base_dmg == 1.0
    w.alive[(w.team == 0)] = False
    w.x[men[0]], w.y[men[0]] = w.bx + 5, w.by + 5
    hp = w.base_hp
    w.step(DT)
    assert w.base_hp == hp - 1 and not w.alive[men[0]]


def test_the_client_sees_the_turncoats_with_the_flag_and_without_any_death(w, rule):
    c = Client()
    c.apply(w.snapshot(want_key=True)[1])
    r = reg(w, sim.LEGIONARY)
    men = np.flatnonzero(w.alive & (w.reg == r))
    rule._betray(r)
    c.apply(w.snapshot()[0])
    for u in men:
        assert c.alive[u] and c.kind[u] == sim.LEGIONARY | sim.KIND_VAMPIRE and u in c.jumped
    assert not IS_MONSTER[sim.LEGIONARY]


def test_a_wave_with_rebels_still_ends(w, rule):
    """Les révoltés comptent comme des monstres : ils marchent sur le QG et finissent par y mourir."""
    for name in ("b", "c", "d"):                          # plus d'IA : rien ne se rebâtit sur leur route
        w.claim_commander(name)
    r = reg(w, sim.AUXILIARY)
    alone(w, r)
    rule._betray(r)
    w.b_type[:] = -1                                      # ni bâtiment à abattre
    for _ in range(int(40 / DT)):
        w.alive[w.team != 1] = False                      # personne sur leur route (les héros reviendraient)
        w.step(DT)
    assert not (w.alive & (w.team == 1)).any()


# ------------------------------------------------------------------ pilums et trait perforant
def test_pila_hit_the_front_only(w):
    r = reg(w, sim.LEGIONARY)
    alone(w, r)
    near, far, back = foe(w, r, 80), foe(w, r, 400), foe(w, r, -80)
    assert cast(w, r)
    assert w.spell_dmg[near] == pytest.approx(70.0) and w.spell_dmg[far] == w.spell_dmg[back] == 0.0


def test_pila_are_not_wasted_on_nobody(w):
    r = reg(w, sim.LEGIONARY)
    alone(w, r)
    assert not cast(w, r) and w.reg_cd[r, 0] == 0.0


def test_piercing_bolt_goes_through_everything_on_its_line(w):
    r = reg(w, sim.BALLISTA)
    alone(w, r)
    line = [foe(w, r, d) for d in (100, 200, 370)]
    side, far = foe(w, r, 200, side=80), foe(w, r, 460)
    f = float(w.reg_face[r])
    assert cast(w, r, float(w.reg_cx[r]) + 50 * math.cos(f), float(w.reg_cy[r]) + 50 * math.sin(f))
    assert (w.spell_dmg[line] == 500.0).all() and w.spell_dmg[side] == w.spell_dmg[far] == 0.0


# ------------------------------------------------------------------ IA et client
def test_the_ai_never_talks_a_regiment_past_the_safe_limit(w, rule):
    r, crier = pair(w, sim.CRIER)
    a = sim.KIND_ABILITIES[sim.CRIER][0]
    rule.quiet[r] = 0.0
    assert rule.ai_aim(crier, a)
    w.reg_gauge[r] = 25.0                                  # 25 + 20 > 40 : un risque, donc non
    assert not rule.ai_aim(crier, a)
    w.reg_gauge[r], rule.quiet[r] = 0.0, 10.0              # hors combat : inutile
    assert not rule.ai_aim(crier, a)


def test_the_ai_represses_the_shaken_and_the_rebellious(w, rule):
    r, com = pair(w, sim.COMMISSAR)
    a = sim.KIND_ABILITIES[sim.COMMISSAR][0]
    assert not rule.ai_aim(com, a)
    w.reg_morale[r] = 20.0
    assert rule.ai_aim(com, a) == (float(w.reg_cx[r]), float(w.reg_cy[r]))
    w.reg_morale[r] = 100.0
    rule.revolt[r] = 2.0
    assert rule.ai_aim(com, a)


def test_hello_carries_the_numbers_of_the_risk(w):
    e = w.static_info()["empire"]
    assert e["speech"] == 20 and e["repress"] == 30 and e["risk"][-1] == 0.35 and sim.LEGIONARY in e["tense"]
    assert sim.PRAETORIAN not in e["tense"]
