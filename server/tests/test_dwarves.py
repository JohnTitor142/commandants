"""Nains (23/12/2026, docs/FACTIONS.md) : enracinement en 3 crans, compétences qui le dépensent, marteliers,
ingénieurs et leurs barricades, canons."""
import math

import numpy as np
import pytest

from app import sim
from app.content import abilities
from app.content.buildings import BARRICADE, BUILDINGS
from app.content.units import KIND_ABILITIES, KIND_SIZE
from app.models import client_msg

DT = 1.0 / sim.TICK_RATE


@pytest.fixture
def w():
    """Commandant 0 nain, tenu par un joueur ; ni horde, ni héros, ni autres régiments sur le chemin."""
    w = sim.World(sim.Settings(monsters=0, factions=("nains",) + ("royaume",) * (sim.OWNERS - 1)))
    assert w.claim_commander("joueur") == 0
    return w


def reg(w, kind):
    """Un régiment de ce type en ligne au commandant 0 (créé près de la ligne s'il n'est pas dans l'armée de départ)."""
    r = np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == 0) & (w.reg_state == sim.REG_LINE))
    if len(r):
        return int(r[0])
    old = reg(w, sim.AXE)                                 # prend la place d'un régiment de brise-fer
    cx, cy, f = float(w.reg_cx[old]), float(w.reg_cy[old]), float(w.reg_face[old])
    w.alive[w.reg == old] = False
    w._free_regiment(old)
    n = w._new_regiment(0, kind, cx, cy, f, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[kind])):
        w._spawn(0, kind, *w._slot_pos(n, s), reg=n, slot=s)
    w.reg_alive[n] = KIND_SIZE[kind]
    return n


def front(w, r, dist, side=0.0):
    f = float(w.reg_face[r])
    return (float(w.reg_cx[r]) + math.cos(f) * dist - math.sin(f) * side,
            float(w.reg_cy[r]) + math.sin(f) * dist + math.cos(f) * side)


def foe(w, r, dist, side=0.0, kind=sim.ORC, hp=1e6):
    u = w._spawn(1, kind, *front(w, r, dist, side))
    w.hp[u] = hp
    return u


def rooted(w, r, cran):
    w.reg_gauge[r] = sim.ROOT_AT[cran - 1] if cran else 0.0
    w._update_factions(0.0)
    assert w.reg_cran[r] == cran


# ------------------------------------------------------------------ enracinement
def test_a_still_regiment_climbs_three_steps_and_a_march_order_resets(w):
    r, sword = reg(w, sim.WARDEN), int(np.flatnonzero(w.reg_kind == sim.SWORD)[0])
    seen = {}
    for i in range(int(23 / DT)):
        w.step(DT)
        seen.setdefault(int(w.reg_cran[r]), (i + 1) * DT)
    assert [round(seen[c], 1) for c in (1, 2, 3)] == list(sim.ROOT_AT)
    assert w.reg_cran[sword] == 0                                   # les autres factions ne s'enracinent pas
    x, y = front(w, r, 100)
    w.order_line(0, [r], x, y, x, y)
    w.step(DT)
    assert w.reg_cran[r] == 0 and w.reg_gauge[r] == 0.0


def test_step_one_takes_less_damage(w):
    r = reg(w, sim.WARDEN)
    lost = []
    for cran in (0, 1):
        u = int(np.flatnonzero(w.alive & (w.reg == r))[0])
        w.hp[u] = 1000.0
        rooted(w, r, cran)
        m = w._spawn(1, sim.ORC, float(w.x[u]) + 5, float(w.y[u]))
        w.hp[w.reg == r] = 1000.0
        w.step(DT)
        lost.append(1000.0 * (w.reg == r).sum() - w.hp[w.reg == r].sum())
        w.alive[m] = False
    assert lost[0] > 0 and lost[1] == pytest.approx(0.75 * lost[0])


def test_step_two_hits_harder_and_shoots_further(w):
    r = reg(w, sim.GUN)
    reach = w.ks[sim.GUN, sim.REACH]
    m = foe(w, r, reach + 40)
    rooted(w, r, 1)
    w.step(DT)
    assert w.hp[m] == 1e6                                            # hors de portée au cran 1
    rooted(w, r, 2)
    w.shot_t[w.reg == r] = 99.0                                      # armes chargées
    w.step(DT)
    assert w.hp[m] < 1e6
    w.x[m], w.y[m] = front(w, r, 200)
    dealt = []
    for cran in (1, 2):
        w.hp[m] = 1e6
        rooted(w, r, cran)
        w.shot_t[w.reg == r] = 99.0
        w.step(DT)
        dealt.append(1e6 - w.hp[m])
    assert dealt[1] == pytest.approx(1.25 * dealt[0])


def test_step_three_halves_lost_morale(w):
    r = reg(w, sim.WARDEN)
    rooted(w, r, 2)
    assert w._morale_factor()[r] == 1.0
    rooted(w, r, 3)
    assert w._morale_factor()[r] == 0.5


def test_a_new_regiment_never_inherits_the_steps_of_the_old_one(w):
    r = reg(w, sim.WARDEN)
    rooted(w, r, 3)
    w.alive[w.reg == r] = False
    w._free_regiment(r)
    n = w._new_regiment(0, sim.WARDEN, 100, 100, 0.0)
    assert n == r and w.reg_gauge[n] == 0 and w.reg_cran[n] == 0


# ------------------------------------------------------------------ compétences
def test_thunderclap_spends_the_steps_and_grows_with_them(w):
    r = reg(w, sim.AXE)
    a = KIND_ABILITIES[sim.AXE][0]
    m, far, back = foe(w, r, 70), foe(w, r, 200), foe(w, r, 60, side=60)
    for cran in (0, 3):
        rooted(w, r, cran)
        w.spell_dmg[:] = 0
        w.kb_t[:] = 0
        w.reg_cd[r] = 0
        assert w.use_ability(0, [r], 0) == 1
        assert w.spell_dmg[m] == pytest.approx(a.damage * (1 + cran)) == w.spell_dmg[back]
        assert w.spell_dmg[far] == 0
        assert w.kb_t[m] * sim.MAX_UNIT_SPEED == pytest.approx(a.knock * (1 + cran))
        assert w.reg_cran[r] == 0 and w.reg_gauge[r] == 0
    d = w.kb_vx[m] * math.cos(w.reg_face[r]) + w.kb_vy[m] * math.sin(w.reg_face[r])
    assert d > 0                                                    # repoussé vers l'avant


def test_an_ability_that_hits_nobody_costs_nothing(w):
    for kind in (sim.AXE, sim.GUN, sim.CANNON, sim.HAMMER):
        r = reg(w, kind)
        rooted(w, r, 3)
        assert w.use_ability(0, [r], 0) == 0
        assert w.reg_cran[r] == 3 and not w.reg_cd[r].any()
    assert any("aucun monstre" in str(m) for m in w.private_out)


def test_salvo_one_shot_each_on_the_toughest_without_overkill(w):
    r = reg(w, sim.GUN)
    n = int(w.reg_alive[r])
    a = KIND_ABILITIES[sim.GUN][0]
    rooted(w, r, 3)
    shot = w.ks[sim.GUN, sim.DPS] * a.salvo * 4 * sim.BONUS[sim.GUN, sim.ORC]
    big = foe(w, r, 300, hp=shot * 2.5)                              # 3 tirs
    mid = [foe(w, r, 250, side=10 * i, hp=shot * 0.9) for i in range(5)]     # 1 tir chacun
    rat = foe(w, r, 60, hp=1.0)
    w._shots = []
    assert w.use_ability(0, [r], 0) == 1
    assert w.spell_dmg[big] == pytest.approx(3 * shot)
    assert all(w.spell_dmg[m] == pytest.approx(shot) for m in mid)
    assert w.spell_dmg[rat] > 0 and w.reg_cran[r] == 0
    assert sum(len(s) for s in w._shots) == n                        # un tir visible par soldat


def test_arquebusiers_reload_between_two_shots(w):
    """Une balle par homme, puis ~5 s à recharger ; l'arme se recharge aussi sans cible."""
    from app.content.units import SHOT_PERIOD
    r = reg(w, sim.GUN)
    n = int(w.reg_alive[r])
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.alive[(w.team == 0) & (w.reg != r)] = False                    # personne d'autre ne tire
    for _ in range(int(7 / DT)):                                     # personne en vue : ils chargent
        w.step(DT)
    assert not len(np.concatenate(w._shots) if w._shots else [])
    m = foe(w, r, 200, hp=1e7)
    ball = w.ks[sim.GUN, sim.DPS] * SHOT_PERIOD[sim.GUN] * sim.BONUS[sim.GUN, sim.ORC]
    fired, times = [], {}
    for i in range(int(8 / DT)):
        w._shots, w.ice_t[m], w.reg_gauge[r] = [], 9.0, 0.0
        hp = float(w.hp[m])
        w.step(DT)
        who = [int(s[0]) for b in w._shots for s in b if int(s[0]) in men]
        if who:
            assert hp - w.hp[m] == pytest.approx(len(who) * ball, rel=0.01)
        else:
            assert w.hp[m] == pytest.approx(hp)                      # rien entre deux balles
        fired += [i * DT] * len(who)
        for u in who:
            times.setdefault(u, []).append(i * DT)
    assert sum(t < 1.0 for t in fired) == n                          # la première salve part tout de suite
    gaps = [b - a for t in times.values() for a, b in zip(t, t[1:], strict=False)]
    assert len(gaps) >= n * 0.9 and min(gaps) > 3.6 and np.mean(gaps) == pytest.approx(5.0, abs=0.4)


def test_shockwave_slows_around_the_hammers(w):
    r = reg(w, sim.HAMMER)
    m = foe(w, r, 100)
    rooted(w, r, 2)
    assert w.use_ability(0, [r], 0) == 1
    assert w.slow[m] == 0.5 and w.slow_t[m] == 5
    assert w.reg_cran[r] == 2                                       # ne dépense rien


def test_hammers_hit_the_whole_cell(w):
    r = reg(w, sim.HAMMER)
    x, y = front(w, r, 30)
    x, y = (x // 48 + 0.5) * 48, (y // 48 + 0.5) * 48
    ms = [w._spawn(1, sim.RAT, x + dx, y) for dx in (-15, 0, 15)]
    w.hp[ms] = 1e6
    w.reg_cx[r], w.reg_cy[r] = x - 20, y
    u = np.flatnonzero(w.alive & (w.reg == r))
    w.x[u], w.y[u] = x - 20, y                                      # tous visent le même
    w.step(DT)
    assert (w.hp[ms] < 1e6).all()


# ------------------------------------------------------------------ canons
def test_cannons_need_the_first_step_and_ignore_what_is_too_close(w):
    r = reg(w, sim.CANNON)
    w.alive[(w.team == 0) & (w.reg != r)] = False                    # seuls sur le terrain
    assert w.reg_alive[r] == 4 and w.reg_gap[r] == 2.5 * sim.SPACING
    m = foe(w, r, 300)
    rooted(w, r, 0)
    w.step(DT)
    assert w.hp[m] == 1e6
    rooted(w, r, 1)
    w.step(DT)
    assert w.hp[m] < 1e6
    w.alive[m] = False
    near = foe(w, r, 80)
    w.step(DT)
    assert w.hp[near] == 1e6


def test_grapeshot_hits_the_cone_even_unrooted(w):
    r = reg(w, sim.CANNON)
    near, side, behind, far = foe(w, r, 60), foe(w, r, 40, side=250), foe(w, r, -60), foe(w, r, 400)
    rooted(w, r, 0)
    assert w.use_ability(0, [r], 0) == 1
    assert w.spell_dmg[near] == KIND_ABILITIES[sim.CANNON][0].damage
    assert not w.spell_dmg[[side, behind, far]].any()


# ------------------------------------------------------------------ barricades
def test_engineers_set_a_barricade_that_stops_monsters_then_falls(w):
    r = reg(w, sim.ENGINEER)
    assert w.use_ability(0, [r], 0) == 0                             # sans point visé : rien
    x, y = front(w, r, 120)
    assert w.use_ability(0, [r], 0, x, y) == 1
    seg = np.flatnonzero(w.b_type == BARRICADE)
    assert len(seg) == 5 and (w.b_prog[seg] == 1).all() and (w.b_owner[seg] == 0).all()
    f = float(w.reg_face[r])
    along = (w.b_x[seg] - w.reg_cx[r]) * math.cos(f) + (w.b_y[seg] - w.reg_cy[r]) * math.sin(f)
    assert np.allclose(along, 120, atol=1.0)                         # en travers, à la distance demandée
    w._update_walls()
    assert w.wall_occ.any()
    for _ in range(int(BUILDINGS[BARRICADE].life / DT) + 2):
        w._update_buildings(DT)
    assert not (w.b_type == BARRICADE).any()
    w._update_walls()
    assert not w.wall_occ.any()


def test_a_barricade_is_kept_in_range_and_one_regiment_answers(w):
    r = reg(w, sim.ENGINEER)
    x, y = front(w, r, 900)
    assert w.use_ability(0, [r], 0, x, y) == 1
    seg = np.flatnonzero(w.b_type == BARRICADE)
    mid = math.hypot(w.b_x[seg].mean() - w.reg_cx[r], w.b_y[seg].mean() - w.reg_cy[r])
    assert mid == pytest.approx(KIND_ABILITIES[sim.ENGINEER][0].range, abs=1)
    w.reg_cd[r] = 0
    assert w.use_ability(0, [r], 0, x, y) == 0 and not w.reg_cd[r].any()       # déjà occupé : rien n'est dépensé


def test_workers_cannot_build_a_barricade(w):
    assert "ingénieurs" in w.can_build(0, BARRICADE, w.bx + 400, w.by)


# ------------------------------------------------------------------ IA, messages
def test_the_ai_spends_steps_only_when_full_or_hurt():
    w = sim.World(sim.Settings(monsters=0, factions=("nains",) * sim.OWNERS))
    r = reg(w, sim.AXE)
    w.phase = sim.PHASE_WAVE
    for i in range(10):
        foe(w, r, 60, side=5 * i)
    mask = np.arange(len(w.reg_state)) == r
    rooted(w, r, 2)
    w._ai_abilities(mask)
    assert w.reg_cran[r] == 2
    w.reg_morale[r] = 40
    w._ai_abilities(mask)
    assert w.reg_cran[r] == 0
    w.reg_morale[r], w.reg_cd[r] = 100, 0
    rooted(w, r, 3)
    w._ai_abilities(mask)
    assert w.reg_cran[r] == 0


def test_the_ai_sets_barricades_towards_the_horde():
    w = sim.World(sim.Settings(monsters=0, factions=("nains",) * sim.OWNERS))
    r = reg(w, sim.ENGINEER)
    w.phase = sim.PHASE_WAVE
    for i in range(10):
        foe(w, r, 200, side=5 * i)
    w._ai_abilities(np.arange(len(w.reg_state)) == r)
    assert (w.b_type == BARRICADE).sum() == 5


def test_messages_carry_the_steps_and_the_aimed_point(w):
    r = reg(w, sim.WARDEN)
    w.reg_gauge[r] = 7.0
    assert w.game_state()["gauges"][r] == [7.0, 0]
    hello = w.static_info()
    assert hello["gauges"][0]["at"] == list(sim.ROOT_AT)
    assert hello["spreads"][sim.CANNON] == 2.5
    assert hello["abilities"][sim.ENGINEER][0]["range"] == 260 and hello["buildings"][BARRICADE]["life"] == 45
    m = client_msg.validate_python({"t": "ability", "regs": [3], "slot": 0, "x": 100, "y": 200})
    assert (m.x, m.y) == (100, 200)
    assert client_msg.validate_python({"t": "ability", "regs": [3], "slot": 0}).x is None
    assert abilities.validate() == []
