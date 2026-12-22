"""Hélior (fort le jour) et Dracula (fort la nuit) : content/heroes/tide.py, helior.py, dracula.py."""
import numpy as np
import pytest

from app import sim
from app.content.heroes import HEROES
from app.content.heroes import dracula as dr
from app.content.heroes import helior as he
from app.content.heroes.tide import PEAK, tide
from app.content.stats import Stat
from app.content.talents import validate
from tests.test_hero import put_hero

DT = 0.05
NOON, MIDNIGHT = 0.25, 0.75


def make(hero, t=0.0, level=6, clear=True):
    """Monde sans vagues ni monstres, un joueur avec ce héros, à l'heure t (elle ne bouge pas). Loin du QG
    et sans régénération ; `clear` : sans aucun soldat."""
    w = sim.World(sim.Settings(monsters=0, waves=0, seed=1))
    o = w.claim_commander("Test")
    assert w.set_hero(o, hero)
    h = w.heroes[o]
    if clear:
        w.alive[(w.team == 0) & (w.reg != w.hero_reg[o])] = False
    put_hero(w, o, 2400.0, 1600.0)
    h.level = level
    h.mods.add("test", Stat.HP_REGEN, mult=0.0)
    h.refresh()
    h.mana = h.mana_max
    w._apply_hero_stats(o)
    w.day_t = t
    u = w.hero_unit(o)
    w.hp[u] = h.hp_max
    w.step(DT)
    return w, o, u, h


def foe(w, x, y, hp=5000.0, kind=sim.RAT):
    u = w._spawn(1, kind, float(x), float(y))
    w.hp[u] = hp
    return u


def run(w, secs):
    for _ in range(round(secs / DT)):
        w.step(DT)


def fx(w):
    return [f["spell"] for f in w.fx_out]


@pytest.mark.parametrize("hero", ["helior", "dracula"])
def test_registry(hero):
    d = HEROES[hero]
    assert len(d.spells) == 4 and d.spells[3].level == 6
    assert validate(d.talents, {s.id for s in d.spells}) == []
    assert sum(n.ranks for n in d.talents) >= 20


def test_power_follows_the_hour():
    assert tide(NOON, night=False) == pytest.approx(1.75) and tide(MIDNIGHT, night=True) == pytest.approx(1.75)
    assert tide(MIDNIGHT, night=False) == pytest.approx(0.45) and tide(NOON, night=True) == pytest.approx(0.45)
    for t in np.linspace(0, 0.999, 60):
        good, bad = (tide(t, night=bool(n)) for n in ((t >= 0.5), (t < 0.5)))
        assert good > 1 > bad


@pytest.mark.parametrize("hero,best,worst", [("helior", NOON, MIDNIGHT), ("dracula", MIDNIGHT, NOON)])
def test_the_hour_changes_attack_armor_and_speed_but_not_hp(hero, best, worst):
    w, o, u, h = make(hero, best)
    strong = (h.stat(Stat.ATTACK), h.stat(Stat.ARMOR), h.stat(Stat.MOVE_SPEED), h.hp_max, w.u_atk[u], w.u_taken[u])
    w.day_t = worst
    w.step(DT)
    weak = (h.stat(Stat.ATTACK), h.stat(Stat.ARMOR), h.stat(Stat.MOVE_SPEED), h.hp_max, w.u_atk[u], w.u_taken[u])
    assert strong[0] == pytest.approx(1.75 / 0.45 * weak[0]) and strong[1] > weak[1] and strong[2] > weak[2]
    assert strong[3] == weak[3]
    assert strong[4] > weak[4] and strong[5] < weak[5]
    assert w.game_state()["heroes"][o]["power"] == pytest.approx(0.45)


@pytest.mark.parametrize("hero,slot,worst", [("helior", 3, MIDNIGHT), ("dracula", 3, NOON)])
def test_the_ultimate_gives_full_power_at_the_worst_hour_then_stops(hero, slot, worst):
    w, o, u, h = make(hero, worst)
    assert h.mechanic.power == pytest.approx(0.45)
    assert w.cast(o, slot)
    assert h.mechanic.power == PEAK
    assert w.u_atk[u] == pytest.approx(h.defn.stats.base(Stat.ATTACK, 6) * PEAK / 30, rel=.02)
    run(w, 9.5)
    assert h.mechanic.power == PEAK
    run(w, 1.0)
    assert h.mechanic.power == pytest.approx(0.45) and f"{hero}_peak_end" in fx(w)


@pytest.mark.parametrize("hero", ["helior", "dracula"])
def test_death_ends_the_ultimate_and_the_revived_hero_has_the_power_of_the_hour(hero):
    w, o, u, h = make(hero, NOON)
    assert w.cast(o, 3)
    w.hp[u] = 0.0
    w.step(DT)
    assert w.hero_position(o) is None and h.mechanic.peak == 0
    w.hero_respawn[o] = 0.0
    run(w, 0.2)
    assert w.hero_position(o) is not None
    assert h.mechanic.power == pytest.approx(1.75 if hero == "helior" else 0.45)
    assert w.u_atk[w.hero_unit(o)] == pytest.approx(h.stat(Stat.ATTACK) / 30)


# ---- Hélior
def test_the_captive_sun_burns_on_its_way_and_bursts_at_the_end():
    w, o, u, h = make("helior", NOON)
    x, y = w.x[u], w.y[u]
    w.u_mute[u] = True
    way, end, side = foe(w, x + 150, y), foe(w, x + 400, y), foe(w, x + 150, y + 250)
    for m in (way, end, side):
        w.ice_t[m] = 99.0
        w.slow[m] = 0.0
    assert w.cast(o, 0, x + 400, y)
    run(w, 1.2)
    assert w.hp[way] < 5000 and w.hp[end] == 5000
    run(w, 1.0)
    assert w.hp[end] < 5000 - he.at(he.ORB_BURST, 6) and w.hp[side] == 5000
    assert "helior_orb_go" in fx(w) and "helior_burst" in fx(w)
    assert not h.mechanic.orbs


@pytest.mark.parametrize("t,power", [(NOON, 1.75), (MIDNIGHT, 0.45)])
def test_the_hammer_hits_with_the_power_of_the_hour_and_pushes(t, power):
    w, o, u, h = make("helior", t)
    w.u_mute[u] = True
    m = foe(w, w.x[u] + 60, w.y[u])
    d = w.x[m] - w.x[u]
    assert w.cast(o, 1)
    w.step(DT)
    assert 5000 - w.hp[m] == pytest.approx(he.at(he.SLAM_HIT, 6) * power, rel=1e-3)
    run(w, 0.3)
    assert np.hypot(w.x[m] - w.x[u], w.y[m] - w.y[u]) > d + 20


def test_the_glow_burns_foes_and_cheers_regiments_for_eight_seconds():
    w, o, u, h = make("helior", NOON, clear=False)
    r = int(np.flatnonzero((w.reg_owner == o) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)[0])
    w.x[u], w.y[u] = w.reg_cx[r], w.reg_cy[r]
    w.reg_morale[r] = 40.0
    assert w.cast(o, 2)
    m = foe(w, w.x[u] + 90, w.y[u], hp=1e6)
    run(w, 2)
    assert w.reg_morale[r] > 43 and w.hp[m] < 1e6
    run(w, 7)
    assert h.mechanic.shine == 0


# ---- Dracula
def test_the_bats_hit_a_cone_and_feed_him():
    w, o, u, h = make("dracula", MIDNIGHT)
    w.u_mute[u] = True
    front, back = foe(w, w.x[u] + 150, w.y[u]), foe(w, w.x[u] - 150, w.y[u])
    w.hp[u] = 300.0
    assert w.cast(o, 0, w.x[u] + 100, w.y[u])
    w.step(DT)
    hit = dr.at(dr.SWARM_HIT, 6) * 1.75
    assert 5000 - w.hp[front] == pytest.approx(hit, rel=1e-3) and w.hp[back] == 5000
    assert w.hp[u] == pytest.approx(300 + hit * dr.SWARM_HEAL, abs=1)


def test_only_hp_really_taken_feed_him():
    w, o, u, h = make("dracula", MIDNIGHT)
    w.u_mute[u] = True
    foe(w, w.x[u] + 150, w.y[u], hp=1.0)
    w.hp[u] = 300.0
    assert w.cast(o, 0, w.x[u] + 100, w.y[u])
    w.step(DT)
    assert w.hp[u] < 301


def test_mist_is_out_of_reach_fast_and_silent_then_he_is_solid_again():
    w, o, u, h = make("dracula", MIDNIGHT)
    speed = h.stat(Stat.MOVE_SPEED)
    m = foe(w, w.x[u] + 15, w.y[u], hp=1e6)
    run(w, 0.5)
    w.hp[u] = hp = 400.0
    assert w.cast(o, 1)
    assert h.stat(Stat.MOVE_SPEED) == pytest.approx(speed * dr.MIST_SPEED) and w.u_air[u]
    assert w.cast(o, 0, w.x[u] + 100, w.y[u]) is None
    before = w.hp[m]
    run(w, 2.0)
    assert w.hp[u] >= hp and w.hp[m] < before
    run(w, 0.6)
    assert not w.u_air[u] and not w.u_mute[u] and h.stat(Stat.MOVE_SPEED) == pytest.approx(speed)
    run(w, 1.0)
    assert w.cast(o, 0, w.x[u] + 100, w.y[u])


def test_the_bite_takes_the_toughest_and_heals():
    w, o, u, h = make("dracula", MIDNIGHT)
    w.u_mute[u] = True
    small, big = foe(w, w.x[u] + 200, w.y[u], hp=1000), foe(w, w.x[u] + 220, w.y[u], hp=4000)
    w.hp[u] = 200.0
    assert w.cast(o, 2, w.x[u] + 210, w.y[u])
    w.step(DT)
    assert w.hp[small] == 1000 and w.hp[big] == pytest.approx(4000 - dr.at(dr.BITE_HIT, 6) * 1.75, rel=1e-3)
    assert w.hp[u] == pytest.approx(200 + dr.HEAL_CAP * h.hp_max, abs=1)


def test_a_bite_without_prey_costs_nothing():
    w, o, u, h = make("dracula", MIDNIGHT)
    mana = h.mana
    w.cast(o, 2, w.x[u] + 200, w.y[u])
    assert h.mana == mana and h.cooldowns[2] <= 0.5 and "dracula_fang" not in fx(w)


def test_bloody_night_slows_drains_and_heals():
    w, o, u, h = make("dracula", NOON)
    w.u_mute[u] = True
    near, away = foe(w, w.x[u] + 150, w.y[u], hp=1e6), foe(w, w.x[u] + 900, w.y[u], hp=1e6)
    w.hp[u] = 200.0
    assert w.cast(o, 3)
    run(w, 1.5)
    assert w.hp[near] < 1e6 and w.slow[near] == dr.NIGHT_SLOW and w.hp[away] == 1e6 and w.hp[u] > 202


@pytest.mark.parametrize("t,heals", [(MIDNIGHT, True), (NOON, False)])
def test_his_blows_heal_him_only_at_night(t, heals):
    w, o, u, h = make("dracula", t)
    m = foe(w, w.x[u] + 15, w.y[u], hp=1e6)
    w.slow[m], w.ice_t[m] = 0.0, 99.0                        # gelé : il ne rend pas les coups
    w.hp[u] = 300.0
    run(w, 1.0)
    assert w.hp[m] < 1e6
    assert (w.hp[u] > 301) == heals


def test_nobody_else_steals_life():
    w = sim.World(sim.Settings(monsters=0, waves=0, seed=1))
    assert not w.u_leech.any()


def test_dying_in_mist_leaves_no_trace():
    w, o, u, h = make("dracula", MIDNIGHT)
    speed = h.stat(Stat.MOVE_SPEED)
    assert w.cast(o, 1)
    w.hp[u] = 0.0
    w.step(DT)
    w.hero_respawn[o] = 0.0
    run(w, 0.2)
    v = w.hero_unit(o)
    assert v >= 0 and not w.u_air[v] and h.stat(Stat.MOVE_SPEED) == pytest.approx(speed)
    assert not h.mechanic.blocks_cast()


def test_a_boss_zone_spares_a_hero_in_mist():
    w, o, u, h = make("dracula", MIDNIGHT)
    h.mods.add("test2", Stat.ARMOR, mult=0.0)
    w.hp[u] = 500.0
    assert w.cast(o, 1)
    w.aoe_dmg[u], w.aoe_hit = 200.0, True
    w.step(DT)
    assert w.hp[u] >= 500.0
    run(w, 3.0)
    w.hp[u] = 500.0
    w.aoe_dmg[u], w.aoe_hit = 200.0, True
    w.step(DT)
    assert w.hp[u] < 400.0


def test_changing_hero_in_mist_leaves_a_normal_hero():
    w, o, u, h = make("dracula", MIDNIGHT)
    assert w.picks_open() and w.cast(o, 1) and w.u_air[u]
    assert w.set_hero(o, "socle")
    assert not w.u_air[u] and not w.u_mute[u] and not w.reg_lock[w.hero_reg[o]]
