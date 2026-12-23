"""Propriété de Dracula : ses victimes se relèvent parfois en vampires (sim.py `raise_vampires`), et sa nuée triple."""
import numpy as np
import pytest

from app import sim
from app.content.heroes import dracula as dr
from tests.test_sim import Client
from tests.test_tide import DT, MIDNIGHT, foe, frozen, make, run


def always(monkeypatch, chance=1.0):
    monkeypatch.setattr(dr, "VAMP_CHANCE", chance)


def vamps(w):
    return np.flatnonzero(w.alive & (w.team == sim.VAMPIRE))


def risen(w, o, x, y, kind=sim.ORC, secs=10.0):
    """Un vampire tout de suite, sans passer par Dracula."""
    w.raise_vampires(o, np.array([foe(w, x, y, kind=kind)]), secs)
    m = np.flatnonzero(w.alive & (w.team == 1) & (w.x == x) & (w.y == y))
    w.alive[m] = False
    w._birth_vampires()
    return int(vamps(w)[-1])


def muted(level=6):
    w, o, u, h = make("dracula", MIDNIGHT, level=level)
    w.u_mute[u] = True
    return w, o, u, h


def test_one_victim_in_ten_rises():
    w, o, u, h = muted()
    n = 3000
    for _ in range(3):
        w.v_born.clear()
        h.mechanic.on_kills(w, o, np.zeros(n, dtype=np.int64))
        assert len(w.v_born) == pytest.approx(0.10 * n, rel=0.25)
    assert (dr.VAMP_CHANCE, dr.VAMP_TIME) == (0.10, 10.0)


@pytest.mark.parametrize("how", ["blow", "spell", "bleed"])
def test_blows_spells_and_bleeding_all_raise_vampires(monkeypatch, how):
    always(monkeypatch)
    w, o, u, h = muted()
    m = foe(w, w.x[u] + (15 if how == "blow" else 150), w.y[u], hp=0.5, kind=sim.ORC)
    if how == "blow":
        w.u_mute[u] = False
    elif how == "spell":
        assert w.cast(o, 0, w.x[u] + 100, w.y[u])
    else:
        w.ignite_units(o, np.array([m]), 50.0, 1.0)
    run(w, 0.1)
    v = vamps(w)
    assert len(v) == 1 and w.kind[v[0]] == sim.ORC and w.v_owner[v[0]] == o
    assert w.hp[v[0]] == w.ks[sim.ORC, sim.HP] and w.u_atk[v[0]] == dr.VAMP_ATK and w.counts()[1] == 0


def test_soldiers_towers_and_other_heroes_raise_nothing(monkeypatch):
    always(monkeypatch)
    w, o, u, h = muted()
    a, b = foe(w, w.x[u] + 150, w.y[u], hp=1.0), foe(w, w.x[u] + 200, w.y[u], hp=1.0)
    w.hit_units((o + 1) % sim.OWNERS, np.array([a]), 10.0)
    towers = w._update_towers

    def shoot(mons, dt):                 # une tour de Dracula : ce n'est pas lui qui tue
        towers(mons, dt)
        if w.alive[b]:
            w.spell_dmg[b], w.spell_by[b] = 10.0, o
    monkeypatch.setattr(w, "_update_towers", shoot)
    run(w, 0.1)
    assert w.counts()[1] == 0 and not len(vamps(w))


def test_a_vampire_rushes_the_nearest_monster_and_fights_ten_seconds():
    w, o, u, h = muted()
    v = risen(w, o, 2600.0, 1600.0)
    near, far = frozen(w, 2700.0, 1600.0), frozen(w, 2400.0, 1900.0)
    run(w, 5.0)
    assert w.hp[near] < 1e6 and w.hp[far] == 1e6
    assert abs(w.x[v] - 2700.0) < 60 and w.anim[v] == sim.ANIM_ATTACK
    run(w, 4.8)
    assert w.alive[v]
    run(w, 0.3)
    assert not w.alive[v]


def test_a_vampire_hits_harder_and_lasts_longer_than_the_monster_it_was():
    lost = []
    for atk, tough in ((1.0, 1.0), (dr.VAMP_ATK, dr.VAMP_TOUGH)):
        w, o, u, h = muted()
        v = risen(w, o, 2600.0, 1600.0)
        w.u_atk[v], w.u_taken[v] = atk, 1.0 / tough
        m = foe(w, 2610.0, 1600.0, hp=1e6, kind=sim.ORC)
        w.hp[v] = 1e6
        run(w, 1.0)
        lost.append((1e6 - w.hp[m], 1e6 - w.hp[v]))
    assert lost[1][0] == pytest.approx(4 * lost[0][0]) and lost[1][1] == pytest.approx(lost[0][1] / 2)


def test_monsters_fight_back_and_a_fallen_vampire_counts_for_nothing():
    w, o, u, h = muted()
    v = risen(w, o, 2600.0, 1600.0)
    foe(w, 2610.0, 1600.0, hp=1e6, kind=sim.ORC)
    w.hp[v] = 2.0
    gold, kills = w.gold[o], w.kills
    run(w, 1.0)
    assert not w.alive[v] and w.kills == kills and w.gold[o] == gold


def test_a_kill_by_a_vampire_pays_but_raises_nobody(monkeypatch):
    always(monkeypatch)
    w, o, u, h = muted()
    risen(w, o, 2600.0, 1600.0)
    foe(w, 2610.0, 1600.0, hp=0.5, kind=sim.ORC)
    gold, xp = w.gold[o], h.xp
    run(w, 0.1)
    assert w.counts()[1] == 0 and len(vamps(w)) == 1
    assert w.gold[o] == pytest.approx(gold + sim.GOLD_BY_KIND[sim.ORC]) and h.xp > xp


def test_vampires_are_nobodys_target_and_do_not_hold_the_wave():
    w, o, u, h = muted()
    v = risen(w, o, w.x[u] + 100, w.y[u])
    hp = w.hp[v]
    assert w.cast(o, 0, w.x[u] + 100, w.y[u])            # sa propre nuée passe à travers
    w.u_mute[u] = False
    run(w, 1.0)
    assert w.hp[v] == hp and w.counts()[1] == 0
    assert w.game_state()["left"] == 0


def test_a_vampire_walks_through_allied_lines():
    w, o, u, h = make("dracula", MIDNIGHT, clear=False)
    w.u_mute[u] = True
    r = int(np.flatnonzero((w.reg_state == sim.REG_LINE) & ~w.reg_hero & (w.reg_alive > 0))[0])
    s = np.flatnonzero(w.alive & (w.reg == r))
    w.alive[(w.team == 0) & (w.reg != r) & (w.reg != w.hero_reg[o])] = False
    w.reg_owner[r] = o
    f = w.reg_face[r]
    cx, cy = w.x[s].mean(), w.y[s].mean()
    v = risen(w, o, cx - 80 * np.cos(f), cy - 80 * np.sin(f), kind=sim.GOBLIN)
    w.v_t[v] = 60.0
    m = frozen(w, cx + 200 * np.cos(f), cy + 200 * np.sin(f))
    for _ in range(400):
        w.step(DT)
        if w.v_goal[v] == m and np.hypot(w.x[v] - w.x[m], w.y[v] - w.y[m]) < 40:
            return
    raise AssertionError("bloqué derrière la ligne")


def test_a_big_vampire_hits_all_around_and_a_vampire_boss_announces_nothing():
    w, o, u, h = muted()
    risen(w, o, 2600.0, 1600.0, kind=sim.WARLORD)
    a, b = frozen(w, 2610.0, 1600.0), frozen(w, 2630.0, 1600.0)
    run(w, 1.0)
    assert w.hp[a] < 1e6 and w.hp[b] < 1e6 and not w.aoes


def test_the_client_knows_a_vampire_and_its_master():
    w, o, u, h = muted()
    c = Client()
    c.apply(w.snapshot(want_key=True)[1])
    v = risen(w, o, 2600.0, 1600.0)
    c.apply(w.snapshot()[0])
    assert c.kind[v] == sim.ORC | sim.KIND_VAMPIRE and (c.flags[v] >> 5) & 3 == o
    late = Client()
    late.apply(w.snapshot(want_key=True)[1])
    assert late.kind[v] == c.kind[v]


def cast_bats(w, o, u, h):
    h.cooldowns[0], h.mana = 0.0, h.mana_max
    assert w.cast(o, 0, w.x[u] + 100, w.y[u])


def test_every_third_swarm_comes_in_three_waves_that_feed_more_and_more():
    w, o, u, h = muted()
    m = frozen(w, w.x[u] + 150, w.y[u])
    hit = dr.at(dr.SWARM_HIT, 6) * 1.75
    for n in range(1, 7):
        w.hp[u], w.hp[m] = 100.0, 1e6
        w.fx_out.clear()
        cast_bats(w, o, u, h)
        run(w, 1.2)
        waves = [f["wave"] for f in w.fx_out if f["spell"] == "dracula_swarm"]
        count, heal = (3, 0.6) if n % 3 == 0 else (1, 0.1)
        assert waves == ([1, 2, 3] if n % 3 == 0 else [0])
        assert 1e6 - w.hp[m] == pytest.approx(count * hit, rel=1e-3)
        assert w.hp[u] == pytest.approx(100 + heal * hit, abs=1)
        assert h.mechanic.state_for_client()["stack"] == n % 3


def test_the_waves_stop_when_he_dies():
    w, o, u, h = muted()
    frozen(w, w.x[u] + 150, w.y[u])
    for _ in range(3):
        cast_bats(w, o, u, h)
        w.step(DT)
    assert len(h.mechanic.waves) == 2
    w.hp[u] = -1.0
    run(w, 1.0)
    assert not h.mechanic.waves


def test_a_vampire_does_not_finish_the_charge_of_the_boss_whose_place_it_takes():
    w, o, u, h = muted()
    v = risen(w, o, 2600.0, 1600.0)
    w.boss_dash[v] = [-1.0, 0.0, 700.0]
    run(w, 0.3)
    assert w.x[v] == pytest.approx(2600.0, abs=1) and not w.boss_dash
