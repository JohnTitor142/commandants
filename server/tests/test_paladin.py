"""Paladin (heroes/paladin.py, fiche docs/heroes/FICHES_REWORK.md § 2) : Ferveur, provocation, Serment, Mur de lumière,
Dernier rempart, talents, réflexes de l'IA."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.content.heroes import PALADIN, paladin
from app.content.spells import validate
from app.content.stats import Stat
from app.content.talents import validate as validate_tree
from app.models import client_msg
from tests.test_hero import DT, put_hero
from tests.test_tide import foe, make

BASH, OATH, WALL, STAND = range(4)
X, Y = 2400.0, 1600.0
BOSS = int(np.flatnonzero(sim.IS_BOSS)[0])


def alone(level=6):
    w, o, u, h = make("socle", level=level)
    return w, o, u, h, h.mechanic


def with_reg(level=6, gap=60.0):
    """Le Paladin et un régiment d'épéistes juste devant lui (à droite), tous les autres soldats retirés."""
    w, o, u, h = make("socle", level=level, clear=False)
    r = next(int(i) for i in np.flatnonzero(w.troop_regs()) if w.reg_owner[i] == o and w.reg_kind[i] == 0)
    w.alive[(w.team == 0) & (w.reg != w.hero_reg[o]) & (w.reg != r)] = False
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.reg_cx[r], w.reg_cy[r], w.reg_face[r] = X + gap, Y, 0.0
    w.reg_tx[r], w.reg_ty[r], w.reg_tface[r] = X + gap, Y, 0.0
    w._set_home([r])
    for i in men:
        w.x[i], w.y[i] = w._slot_pos(r, int(w.slot[i]))
    put_hero(w, o, X, Y)
    w.humans.update({i: "J" for i in range(4)})
    w.step(DT)
    return w, o, w.hero_unit(o), w.heroes[o], w.heroes[o].mechanic, r, np.flatnonzero(w.alive & (w.reg == r))


def spend(w, secs):
    for _ in range(round(secs / DT)):
        w.step(DT)


def fx(w, kind):
    return [m for m in w.fx_out if m.get("spell") == kind]


def wound(w, units, amount):
    """Dégâts bruts à ces unités, sur UN pas."""
    w.aoe_dmg[units] += amount
    w.aoe_hit = True
    w.step(DT)


def test_data_is_valid_and_it_is_the_default_hero():
    from app.content.heroes import DEFAULT_HERO
    assert validate(PALADIN.spells) == []
    assert validate_tree(PALADIN.talents, {s.id for s in PALADIN.spells}, PALADIN.ai_talents) == []
    assert PALADIN.id == "socle" == DEFAULT_HERO and PALADIN.name == "Paladin"
    assert sum(n.ranks for n in PALADIN.talents) > 20
    assert PALADIN.stats.base(Stat.ARMOR, 1) == 25


def test_fervor_rises_with_wounds_falls_when_calm_and_can_be_kept():
    w, o, u, h, m = alone()
    wound(w, u, 0.3 * h.hp_max / w.u_taken[u])
    assert m.fervor == pytest.approx(30, abs=1) and not m.blessing
    w.hp[u] = h.hp_max
    wound(w, u, 0.3 * h.hp_max / w.u_taken[u])
    assert m.blessing
    assert w.hero_input(o, {"op": 1, "on": 0}) and m.keep and not m.blessing
    assert w.cast(o, BASH, X + 50, Y) and m.fervor == pytest.approx(60, abs=1)          # gardée
    assert not w.hero_input(o, {"op": 9})
    w.hero_input(o, {"op": 1, "on": 1})
    h.cooldowns[BASH] = 0
    assert w.cast(o, BASH, X + 50, Y) and m.fervor == pytest.approx(10, abs=1)
    m.fervor = 40.0
    spend(w, 7.5)
    assert m.fervor == 40.0
    spend(w, 3)
    assert 20 < m.fervor < 32


def test_shield_bash_hurts_pushes_and_provokes_only_the_cone():
    w, o, u, h, m = alone()
    front, side, boss = foe(w, X + 60, Y), foe(w, X, Y + 90), foe(w, X + 80, Y, kind=BOSS)
    w.cast(o, BASH, X + 100, Y)
    assert w.spell_dmg[front] > 0 and w.spell_dmg[side] == 0
    assert w.taunt_t[front] > 3.9 and w.taunt_t[side] == 0 and w.taunt_t[boss] == 0
    x0 = w.x[front]
    spend(w, 0.15)
    assert w.x[front] > x0 + 10


def test_blessed_bash_is_wider_and_stuns():
    w, o, u, h, m = alone()
    side = foe(w, X + 30, Y + 90)
    m.fervor = 50.0
    w.cast(o, BASH, X + 100, Y)
    assert w.spell_dmg[side] > 0 and w.ice_t[side] == pytest.approx(paladin.SHOVE_STUN) and m.fervor == 0


def test_a_provoked_monster_leaves_its_prey_for_the_paladin():
    w, o, u, h, m, r, men = with_reg()
    prey = men[int(np.argmin(np.hypot(w.x[men] - X, w.y[men] - Y)))]
    rat = foe(w, X - 60, Y, hp=1e6)                       # derrière le Paladin, rien ne les sépare
    w.taunt_units(o, np.array([rat]), 4.0)
    spend(w, 2)
    assert w._hero_units()[o] == u and math.hypot(w.x[rat] - w.x[u], w.y[rat] - w.y[u]) < 60
    assert w.hp[u] < h.hp_max and w.hp[prey] > 0
    # barré par la ligne : il frappe ce qui lui bouche la route au lieu d'attendre
    orc = foe(w, float(w.x[men].max()) + 18, Y, hp=1e6)
    w.taunt_units(o, np.array([orc]), 4.0)
    w.step(DT)
    tgt = np.array([men[0]])
    w._taunted(np.array([orc]), tgt)
    assert tgt[0] == men[0]
    w.taunt_t[:] = 0
    free = foe(w, X - 200, Y, hp=1e6)
    w.taunt_units(o, np.array([free]), 4.0)
    tgt = np.array([men[0]])
    w._taunted(np.array([free]), tgt)
    assert tgt[0] == -1


def test_oath_moves_part_of_the_damage_to_the_paladin_through_his_armour():
    w, o, u, h, m, r, men = with_reg()
    assert w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r]) is None                       # aucun régiment désigné
    assert w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r) and fx(w, "paladin_link")[0]["regs"] == [r]
    hp, mine = w.hp[men].copy(), w.hp[u]
    wound(w, men, 10.0)
    lost = float((hp - w.hp[men]).sum())
    assert lost == pytest.approx(10 * len(men) * w.f_taken[r] * 0.6, rel=0.01)
    assert mine - w.hp[u] == pytest.approx(10 * len(men) * 0.4 * w.u_taken[u], rel=0.02)
    assert m.fervor == pytest.approx(200 * (mine - w.hp[u]) / h.hp_max, rel=0.05)   # deux fois plus vite
    spend(w, 8.1)
    assert not m.vows and fx(w, "paladin_unlink")[0]["how"] == "end"


def test_oath_breaks_far_away_or_before_killing_him():
    w, o, u, h, m, r, men = with_reg()
    w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r)
    w.hp[u] = 0.2 * h.hp_max
    wound(w, men, 60.0)
    assert not m.vows and fx(w, "paladin_unlink")[0]["how"] == "hurt"
    assert w.hp[u] == pytest.approx(0.15 * h.hp_max, rel=0.02)
    h.cooldowns[OATH] = 0
    w.hp[u] = h.hp_max
    w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r)
    put_hero(w, o, X - 500, Y)
    w.step(DT)
    assert not m.vows and fx(w, "paladin_unlink")[-1]["how"] == "far"
    h.cooldowns[OATH] = 0
    assert w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r) is None                     # trop loin : rien n'est payé
    assert h.cooldowns[OATH] == 0


def test_blessed_oath_gives_half_back_as_healing():
    w, o, u, h, m, r, men = with_reg()
    m.fervor = 60.0
    w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r)
    wound(w, men, 20.0)
    taken, before = m.vows[0]["taken"], float(w.hp[men].sum())
    spend(w, 8.1)
    assert float(w.hp[men].sum()) - before == pytest.approx(taken / 2, rel=0.02)
    assert w.scores.heal[o].sum() >= taken / 2 * 0.98


def test_oath_talents_double_living_shield_and_martyr():
    w, o, u, h, m, r, men = with_reg(level=17)
    h.ranks.update({paladin.T_DOUBLE: 1, paladin.T_LIVING: 1, paladin.T_MARTYR: 1})
    w.cast(o, OATH, w.reg_cx[r], w.reg_cy[r], r)
    assert [v["reg"] for v in m.vows] == [r] and m.vows[0]["share"] == 0.40          # personne d'autre à lier
    w.reg_morale[r] = 0.5
    w.reg_morale[r] = -5
    w.step(DT)
    w.step(DT)
    assert w.reg_waver[r] == 0 and w.reg_state[r] == sim.REG_LINE
    top = w.ks[w.kind[men], sim.HP]
    w.hp[men] = top * 0.3
    w.hp[u] = -1
    w.step(DT)
    w.step(DT)
    alive = men[w.alive[men]]
    assert w.hp[alive] == pytest.approx(w.ks[w.kind[alive], sim.HP] * 0.7, rel=0.02)
    assert fx(w, "paladin_unlink")[-1]["how"] == "death" and m.fervor == 0


def test_double_oath_links_the_nearest_ally_at_a_smaller_share():
    w, o, u, h = make("socle", level=6, clear=False)
    h.ranks[paladin.T_DOUBLE] = 1
    a, b = [int(i) for i in np.flatnonzero(w.troop_regs())][:2]
    for r, dy in ((a, -60), (b, 60)):
        men = np.flatnonzero(w.alive & (w.reg == r))
        w.x[men] += X + 60 - w.reg_cx[r]
        w.y[men] += Y + dy - w.reg_cy[r]
        w.reg_cx[r], w.reg_cy[r] = X + 60, Y + dy
    assert w.cast(o, OATH, X + 60, Y - 60, a)
    assert [(v["reg"], v["share"]) for v in h.mechanic.vows] == [(a, 0.25), (b, 0.25)]


@pytest.mark.parametrize("to, centre, ang", [(None, (2500, 1600), 90), ((2500, 1900), (2500, 1690), 90),
                                             ((2700, 1600), (2590, 1600), 0)])
def test_the_wall_is_drawn_or_faces_him(to, centre, ang):
    w, o, u, h, m = alone()
    assert w.cast(o, WALL, X + 100, Y, to=to)
    f = fx(w, "paladin_light")[0]
    assert (f["x"], f["y"]) == centre and f["len"] == 180 and abs(math.degrees(f["ang"])) == pytest.approx(ang, abs=1)
    spend(w, 6.1)
    assert w.light_walls == []


def test_the_wall_stops_ground_monsters_only():
    w, o, u, h, m = alone()
    w.cast(o, WALL, X + 100, Y)
    ground = [foe(w, X + 180, Y + dy) for dy in (-30, 0, 30)]
    inside = foe(w, X + 100, Y)
    bat = foe(w, X + 180, Y, kind=7)
    w.humans.update({i: "J" for i in range(4)})
    for _ in range(60):
        w.taunt_t[ground], w.taunt_by[ground] = 1.0, o                   # tous marchent droit sur lui
        w.taunt_t[bat], w.taunt_by[bat] = 1.0, o
        w.hp[u] = h.hp_max
        w.step(DT)
    assert min(w.x[g] for g in ground if abs(w.y[g] - Y) < 80) > X + 105
    assert w.x[inside] > X + 105                                         # pris dedans : rejeté côté ennemi
    assert w.x[bat] < X + 60


def test_blessed_wall_is_longer_and_shelters_the_soldiers_behind():
    w, o, u, h, m, r, men = with_reg()
    m.fervor = 50.0
    w.cast(o, WALL, X + 90, Y)
    assert fx(w, "paladin_light")[0]["len"] == 260
    hp = w.hp[men].copy()
    wound(w, men, 10.0)
    assert (hp - w.hp[men]).min() == pytest.approx(8.0 * w.f_taken[r], rel=0.01)


def test_wall_talents_burn_and_advance():
    w, o, u, h, m = alone(level=13)
    h.ranks.update({paladin.T_BURN: 1, paladin.T_PACE: 1})
    w.cast(o, WALL, X + 100, Y)
    rat = foe(w, X + 125, Y)
    w.step(DT)
    assert w.burn_t[rat] > 0
    spend(w, 3)
    assert w.light_walls[0]["x"] == pytest.approx(X + 100 + 3.05 * paladin.WALL_PACE, abs=2)


def test_last_stand_protects_the_line_and_cannot_kill_him():
    w, o, u, h, m, r, men = with_reg()
    assert w.cast(o, STAND) and w.cast(o, STAND) is None
    w.step(DT)
    w.reg_morale[r] = 50.0
    hp = w.hp[men].copy()
    wound(w, men, 10.0)
    assert (hp - w.hp[men]).max() == pytest.approx(6.0 * w.f_taken[r], rel=0.01)
    w.hp[men[:5]] = -1                                                    # cinq morts : le moral ne bouge pas
    w.step(DT)
    assert w.reg_morale[r] >= 50.0
    wound(w, u, 1e5)
    assert w.alive[u] and w.hp[u] >= 1.0
    rat = foe(w, X - 120, Y, hp=1e6)
    left = m.stand
    w.order_line(o, [int(w.hero_reg[o])], X - 400, Y, X - 400, Y)
    spend(w, left - 0.2)
    assert w.x[u] == pytest.approx(X, abs=30)                             # il ne bouge plus
    w.hp[u] = h.hp_max
    hp0 = w.hp[rat]
    spend(w, 0.4)
    assert hp0 - w.hp[rat] >= paladin.at(paladin.DAWN_CAP, 6) * 0.99      # beaucoup encaissé : au plafond
    assert w.hp[u] >= h.hp_max * 0.9 and w.kb_t[rat] > 0             # il se relève, la horde est repoussée
    assert m.stand == 0 and m.fervor == 100 and fx(w, "paladin_dawn")[0]["power"] == 1.0
    spend(w, 2)
    assert w.x[u] < X - 30                                                # l'ordre reçu attendait


def test_reprisals_send_contact_blows_back():
    w, o, u, h, m = alone()
    rat = foe(w, X + 15, Y, hp=1e6)
    w.u_mute[u] = True
    w.step(DT)
    assert w.hp[rat] == 1e6
    h.ranks[paladin.T_THORNS] = 1
    w.x[rat], w.y[rat] = w.x[u] + 12, w.y[u]
    w.step(DT)
    assert w.hp[rat] < 1e6


def test_he_saves_a_wavering_regiment_from_further_away(monkeypatch):
    monkeypatch.setattr(sim, "WAVER_TIME", 6.0)
    w, o, u, h, m, r, men = with_reg(gap=200)
    assert w.rescue_r(o) == 240
    w.reg_morale[r] = -5
    spend(w, 3)
    assert w.reg_waver[r] == 0 and w.reg_state[r] == sim.REG_LINE
    assert any(f["t"] == "waver" and f["stage"] == "saved" and f["how"] == "hero" for f in w.fx_out)


def test_ai_reflexes_oath_wall_and_bash():
    w, o, u, h, m, r, men = with_reg()
    m.ai_cast(w, o, u)
    assert h.cooldowns == [0.0] * 4                                       # personne : il ne gaspille rien
    edge = float(w.x[men].max())
    for k in range(20):
        foe(w, edge + 25 + 6 * (k % 3), Y - 60 + 6 * k)
    w.reg_morale[r] = 30.0
    m.ai_cast(w, o, u)
    assert h.cooldowns[OATH] > 0 and h.cooldowns[WALL] > 0 and h.cooldowns[STAND] == 0
    assert m.vows[0]["reg"] == r
    wall = w.light_walls[0]
    assert wall["x"] > w.reg_cx[r] and abs(wall["ty"]) > 0.9              # entre la ligne et la horde, face à elle
    for k in range(8):
        foe(w, X - 60, Y - 20 + 5 * k)
    m.ai_cast(w, o, u)
    assert h.cooldowns[BASH] > 0


def test_state_message_and_drawn_cast_message():
    w, o, u, h, m = alone()
    st = w.player_state(o)["hero"]["mech"]
    assert st["kind"] == "paladin" and st["fervor"] == 0 and st["wall"] == [180.0, 260.0]
    msg = client_msg.validate_python({"t": "cast", "slot": 2, "x": 10, "y": 20, "x2": 50, "y2": 60})
    assert (msg.x2, msg.y2) == (50, 60)
