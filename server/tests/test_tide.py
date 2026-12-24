"""Excanor (`helior`, fort le jour) et Dracula (fort la nuit) : content/heroes/tide.py, helior.py, dracula.py."""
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
    sizes = h.stat(Stat.RANGE)
    strong = (h.stat(Stat.ATTACK), h.stat(Stat.ARMOR), h.stat(Stat.MOVE_SPEED), h.hp_max, w.u_atk[u], w.u_taken[u])
    w.day_t = worst
    w.step(DT)
    weak = (h.stat(Stat.ATTACK), h.stat(Stat.ARMOR), h.stat(Stat.MOVE_SPEED), h.hp_max, w.u_atk[u], w.u_taken[u])
    assert strong[0] == pytest.approx(1.75 / 0.45 * weak[0]) and strong[1] > weak[1] and strong[2] > weak[2]
    assert strong[3] == weak[3]
    assert strong[5] < weak[5] and (strong[4] > weak[4] or hero == "helior")
    assert (sizes > h.stat(Stat.RANGE)) == (hero == "helior")
    assert w.game_state()["heroes"][o]["power"] == pytest.approx(0.45)


def test_plein_midi_gives_full_power_at_midnight_then_stops():
    w, o, u, h = make("helior", MIDNIGHT)
    assert h.mechanic.power == pytest.approx(0.45)
    assert w.cast(o, 3)
    assert h.mechanic.power == PEAK
    assert h.stat(Stat.ATTACK) == pytest.approx(h.defn.stats.base(Stat.ATTACK, 6) * PEAK, rel=.02)
    run(w, 9.5)
    assert h.mechanic.power == PEAK
    run(w, 1.0)
    assert h.mechanic.power == pytest.approx(0.45) and "helior_peak_end" in fx(w)


@pytest.mark.parametrize("hero", ["helior", "dracula"])
def test_death_ends_the_ultimate_and_the_revived_hero_has_the_power_of_the_hour(hero):
    w, o, u, h = make(hero, NOON)
    assert w.cast(o, 3)
    w.hp[u] = 0.0
    w.step(DT)
    assert w.hero_position(o) is None and h.mechanic.peak == 0 and getattr(h.mechanic, "blood", 0) == 0
    w.hero_respawn[o] = 0.0
    run(w, 0.2)
    assert w.hero_position(o) is not None
    assert h.mechanic.power == pytest.approx(1.75 if hero == "helior" else 0.45)
    assert w.u_atk[w.hero_unit(o)] == pytest.approx(0 if hero == "helior" else h.stat(Stat.ATTACK) / 30)


# ---- Excanor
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


def frozen(w, x, y, hp=1e6, kind=sim.RAT):
    m = foe(w, x, y, hp, kind)
    w.ice_t[m], w.slow[m] = 99.0, 0.0
    return m


def test_the_captive_sun_hurts_what_it_crosses():
    w, o, u, h = make("helior", NOON)
    w.u_mute[u] = True
    m = frozen(w, w.x[u] + 150, w.y[u])
    assert w.cast(o, 0, w.x[u] + 420, w.y[u])
    run(w, 3.0)
    assert 1e6 - w.hp[m] >= 2.9 * he.at(he.ORB_TICK, 6) * 1.75


def test_the_axe_hits_slowly_and_everything_in_front():
    w, o, u, h = make("helior", NOON)
    x, y = w.x[u], w.y[u]
    a, b, back, far = frozen(w, x + 40, y), frozen(w, x + 45, y + 40), frozen(w, x - 60, y), frozen(w, x + 140, y)
    run(w, 0.3)
    hit = h.stat(Stat.ATTACK) * he.SWING_EVERY * he.SWING_SHARE
    assert 1e6 - w.hp[a] == pytest.approx(hit, rel=1e-3) and 1e6 - w.hp[b] == pytest.approx(hit, rel=1e-3)
    assert w.hp[back] == w.hp[far] == 1e6
    run(w, 1.0)
    assert 1e6 - w.hp[a] == pytest.approx(hit, rel=1e-3)                    # pas avant SWING_EVERY
    run(w, 1.2)
    assert 1e6 - w.hp[a] == pytest.approx(2 * hit, rel=1e-3) and fx(w).count("helior_swing") == 2


def test_a_monster_killed_by_the_axe_pays_its_gold_once():
    w, o, u, h = make("helior", NOON)
    foe(w, w.x[u] + 40, w.y[u], hp=1.0)
    gold, xp = w.gold[o], h.xp
    run(w, 0.3)
    assert w.gold[o] - gold == pytest.approx(sim.GOLD_BY_KIND[sim.RAT]) and h.xp > xp


def test_the_axe_reaches_further_at_noon():
    assert he.grow(1.75) > 2 * he.grow(0.45)
    for t, hit in ((NOON, True), (MIDNIGHT, False)):
        w, o, u, h = make("helior", t)
        m = frozen(w, w.x[u] + 80, w.y[u])
        run(w, 0.3)
        assert (w.hp[m] < 1e6) == hit


@pytest.mark.parametrize("t,power", [(NOON, 1.75), (MIDNIGHT, 0.45)])
def test_the_cleave_follows_the_hour_in_damage_reach_and_width(t, power):
    w, o, u, h = make("helior", t)
    w.u_mute[u] = True
    x, y, g = w.x[u], w.y[u], he.grow(power)
    r, half = 150 * g, he.CLEAVE_HALF * g
    near = frozen(w, x + 0.6 * r, y)
    inside = frozen(w, x + 0.8 * r * np.cos(half - .1), y + 0.8 * r * np.sin(half - .1))
    wide = frozen(w, x + 0.8 * r * np.cos(half + .1), y + 0.8 * r * np.sin(half + .1))
    far = frozen(w, x + r + 8, y)
    assert w.cast(o, 1, x + 30, y)
    h.mechanic.wait = 99.0
    w.step(DT)
    for m in (near, inside):
        assert 1e6 - w.hp[m] == pytest.approx(he.at(he.CLEAVE_HIT, 6) * power, rel=1e-3)
    assert w.hp[wide] == w.hp[far] == 1e6
    run(w, 0.3)
    assert w.x[near] > x + 0.6 * r + 20
    f = next(f for f in w.fx_out if f["spell"] == "helior_cleave")
    assert f["len"] == round(r) and h.mechanic.state_for_client()["grow"] == pytest.approx(g, abs=1e-3)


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


def test_each_bats_talent_adds_its_effect():
    for ranks in ((), ("bourrasque",), ("bourrasque", "engourdissement"),
                  ("bourrasque", "engourdissement", "hemorragie")):
        w, o, u, h = make("dracula", MIDNIGHT, level=9)
        w.u_mute[u] = True
        h.points = 9
        assert all(h.learn(t) for t in ranks)
        m = frozen(w, w.x[u] + 150, w.y[u])
        w.ice_t[m] = 0.0
        w.slow[m] = w.slow_m[m] = 1.0
        x = w.x[m]
        assert w.cast(o, 0, w.x[u] + 100, w.y[u])
        w.step(DT)
        assert (w.kb_t[m] > 0) == (len(ranks) >= 1) and (w.slow[m] < 1) == (len(ranks) >= 2)
        after = w.hp[m]
        run(w, 0.2)
        assert (w.x[m] > x + 20) == (len(ranks) >= 1) and (w.hp[m] < after) == (len(ranks) >= 3)


def test_the_bat_is_fast_ignored_and_silent():
    w, o, u, h = make("dracula", MIDNIGHT)
    speed = h.stat(Stat.MOVE_SPEED)
    m = foe(w, w.x[u] + 15, w.y[u], hp=1e6)
    run(w, 0.5)
    w.hp[u] = hp = 400.0
    assert w.cast(o, 1)
    assert h.stat(Stat.MOVE_SPEED) == pytest.approx(speed * dr.BAT_SPEED) and w.u_air[u] and w.u_fly[u]
    assert u not in w._lure(np.array([u]))
    w.step(DT)
    before = w.hp[m]
    assert w.cast(o, 0, w.x[u] + 100, w.y[u]) is None
    run(w, 2.8)
    assert w.hp[u] >= hp and w.hp[m] == before
    run(w, 0.3)
    assert not w.u_air[u] and not w.u_fly[u] and not w.reg_fly[w.hero_reg[o]]
    assert h.stat(Stat.MOVE_SPEED) == pytest.approx(speed) and not h.mechanic.blocks_cast()


def test_coming_back_pushes_and_weakens_for_ten_seconds():
    w, o, u, h = make("dracula", MIDNIGHT)
    assert w.cast(o, 1)
    run(w, 2.5)
    w.u_mute[u] = True
    near, away = frozen(w, w.x[u] + 60, w.y[u]), frozen(w, w.x[u] + 400, w.y[u])
    d = w.x[near] - w.x[u]
    run(w, 1.0)
    w.u_mute[u] = True
    assert w.x[near] - w.x[u] > d + 50 and "dracula_rise" in fx(w)
    for m, k in ((near, 1.5), (away, 1.0)):
        hp = w.hp[m]
        w.hit_units(o, np.array([m]), 100.0)
        w.step(DT)
        assert hp - w.hp[m] == pytest.approx(100 * k)
    run(w, 10.0)
    hp = w.hp[near]
    w.hit_units(o, np.array([near]), 100.0)
    w.step(DT)
    assert hp - w.hp[near] == pytest.approx(100)


def test_a_reused_unit_number_is_not_weak():
    w, o, u, h = make("dracula", MIDNIGHT)
    m = foe(w, w.x[u] + 500, w.y[u])
    w.weaken_units(np.array([m]), 1.5, 10.0)
    w.alive[m] = False
    w._spawn_monsters(1, [sim.RAT])
    assert w.alive[m] and w.u_taken[m] == 1.0 and w.vuln_t[m] == 0


@pytest.mark.parametrize("x0", [1400, 1500, 1560])
def test_landing_just_before_a_rock_does_not_strand_him(x0):
    w, o, u, h = make("dracula", MIDNIGHT)
    r = int(w.hero_reg[o])
    w.carry_hero(o, x0, 750.0, 0.0)
    w.stop_hero(o, x0, 750.0)
    assert w.cast(o, 1)
    w.order_line(o, [r], 2410, 750, 2410, 750)
    run(w, 40)
    assert np.hypot(w.x[u] - 2410, w.y[u] - 750) < 30


def test_the_bat_crosses_rocks_and_never_ends_inside():
    w, o, u, h = make("dracula", MIDNIGHT)
    i, j = np.nonzero(w.blocked & (np.indices(w.blocked.shape)[0] > 4))
    k = len(i) // 2
    rx, ry = (i[k] + .5) * sim.CELL, (j[k] + .5) * sim.CELL
    gx, gy = w.nearest_ground(rx, ry)
    put_hero(w, o, gx, gy)
    assert w.cast(o, 1)
    w.order_line(o, [int(w.hero_reg[o])], rx, ry, rx, ry)
    run(w, 2.9)
    assert w.over_perch(w.x[u], w.y[u])
    run(w, 2.0)
    assert not h.mechanic.flying and not w.over_perch(w.x[u], w.y[u]) and not w.reg_lock[w.hero_reg[o]]
    assert "dracula_rise" in fx(w)


def test_a_boss_does_not_aim_at_the_bat():
    w, o, u, h = make("dracula", MIDNIGHT)
    w.phase = sim.PHASE_WAVE
    b = foe(w, w.x[u] + 60, w.y[u], hp=1e6, kind=16)
    w.boss_cd[b] = 0.0
    assert w.cast(o, 1)
    w._update_bosses(DT)
    assert not w.aoes
    w.u_air[u] = False
    w._update_bosses(DT)
    assert w.aoes


def ally(w, o):
    """Un régiment d'un AUTRE commandant, au contact du héros ; tous les autres sont écartés."""
    r = int(np.flatnonzero((w.reg_owner != o) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)[0])
    u = np.flatnonzero(w.alive & (w.reg == r))
    h = w.hero_unit(o)
    w.alive[(w.team == 0) & (w.reg != r) & (np.arange(len(w.alive)) != h)] = False
    put_hero(w, o, float(w.x[u].mean()) + 60, float(w.y[u].mean()))
    return r, u


@pytest.mark.parametrize("rank,bonus", [(0, .10), (1, .15), (2, .20)])
def test_biting_an_allied_regiment_heals_and_strengthens(rank, bonus):
    w, o, u, h = make("dracula", MIDNIGHT, clear=False)
    r, men = ally(w, o)
    h.points = 5
    assert all(h.learn("soif") for _ in range(rank))
    atk, top = h.stat(Stat.ATTACK), h.hp_max
    w.hp[u] = 0.4 * top
    w.hp[men[0]] = 2.0
    before = w.hp[men].copy()
    assert w.cast(o, 2, w.x[u], w.y[u], r)
    assert w.hp[u] == pytest.approx(top * (0.4 + dr.ALLY_HEAL * 0.6))
    lost = before - w.hp[men]
    assert w.hp[men[0]] == 1.0 and np.allclose(lost[1:], dr.ALLY_COST * w.ks[w.kind[men[1:]], sim.HP])
    assert h.stat(Stat.ATTACK) == pytest.approx(atk * (1 + bonus))
    assert h.mechanic.might == pytest.approx(1.75 * (1 + bonus))
    run(w, 10.1)
    assert h.stat(Stat.ATTACK) == pytest.approx(atk) and w.alive[men].all()


def test_a_regiment_out_of_reach_or_not_a_regiment_costs_nothing():
    w, o, u, h = make("dracula", MIDNIGHT, clear=False)
    r, men = ally(w, o)
    hp = w.hp[men].copy()
    put_hero(w, o, float(w.x[men].max()) + 260, float(w.y[men].mean()))
    mana = h.mana
    foe(w, w.x[u] + 20, w.y[u])
    for reg in (r, int(w.hero_reg[o]), 63, 255):
        assert w.cast(o, 2, w.x[u], w.y[u], reg) is None         # jamais « à défaut » un monstre à côté
    assert h.mana == mana and h.cooldowns[2] == 0 and (w.hp[men] == hp).all()


def test_drinking_again_does_not_add_up():
    w, o, u, h = make("dracula", MIDNIGHT, clear=False)
    r, _ = ally(w, o)
    atk = h.stat(Stat.ATTACK)
    for _ in range(3):
        h.cooldowns[2], h.mana = 0.0, h.mana_max
        assert w.cast(o, 2, w.x[u], w.y[u], r)
    assert h.stat(Stat.ATTACK) == pytest.approx(atk * 1.1)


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
    assert h.mana == mana and h.cooldowns[2] == 0 and "dracula_fang" not in fx(w)


def test_bloody_night_lasts_fifteen_seconds_and_stays_weak_at_noon():
    w, o, u, h = make("dracula", NOON)
    w.u_mute[u] = True
    near, away = frozen(w, w.x[u] + 150, w.y[u]), frozen(w, w.x[u] + 900, w.y[u])
    w.ice_t[near] = 0.0
    w.hp[u] = 200.0
    assert w.cast(o, 3)
    run(w, 1.5)
    assert h.mechanic.power == pytest.approx(0.45)
    assert w.hp[near] < 1e6 and w.slow[near] <= dr.NIGHT_SLOW and w.hp[away] == 1e6 and w.hp[u] > 201
    w.ice_t[near] = 99.0
    run(w, 13.0)
    assert h.mechanic.blood > 0
    run(w, 1.0)
    hp = w.hp[near]
    run(w, 1.0)
    assert h.mechanic.blood == 0 and w.hp[near] == hp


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


def test_dying_as_a_bat_leaves_no_trace():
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


def test_a_boss_zone_spares_the_bat():
    w, o, u, h = make("dracula", MIDNIGHT)
    h.mods.add("test2", Stat.ARMOR, mult=0.0)
    w.hp[u] = 500.0
    assert w.cast(o, 1)
    w.aoe_dmg[u], w.aoe_hit = 200.0, True
    w.step(DT)
    assert w.hp[u] >= 500.0
    run(w, 3.2)
    w.hp[u] = 500.0
    w.aoe_dmg[u], w.aoe_hit = 200.0, True
    w.step(DT)
    assert w.hp[u] < 400.0


def test_changing_hero_as_a_bat_leaves_a_normal_hero():
    w, o, u, h = make("dracula", MIDNIGHT)
    assert w.picks_open() and w.cast(o, 1) and w.u_air[u]
    assert w.set_hero(o, "socle")
    assert not (w.u_air[u] or w.u_mute[u] or w.u_fly[u] or w.reg_fly[w.hero_reg[o]] or w.reg_lock[w.hero_reg[o]])
