"""Héros minimal (étape H2) : un régiment d'un seul homme par commandant (type HERO), immunisé au moral, qui
réapparaît au QG après sa mort et se soigne près du QG ; héros IA prudent ; état public dans game_state().
Étape H3 (fin du fichier) : XP partagée comme l'or, niveaux, points de talent, statistiques appliquées."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app.content.heroes import XP_LEVELS
from app.content.stats import Stat
from app.content.units import GOLD_BY_KIND, XP_BY_KIND
from app.sim import (
    BASE_X,
    BASE_Y,
    DPS,
    HEADER,
    HERO,
    HERO_REGEN,
    HERO_REGEN_R,
    HP,
    KIND_STATS,
    MAX_REGS_PER_OWNER,
    ORC,
    OWNERS,
    PHASE_LOST,
    PHASE_PAUSE,
    PHASE_WAVE,
    RAT,
    REG_DTYPE,
    REG_EMPTY,
    REG_LINE,
    REG_REFORM,
    REG_ROUT,
    TICK_RATE,
    Settings,
    World,
    hero_respawn_delay,
    hero_spawn,
)
from tests.test_sim import Client

DT = 1 / TICK_RATE
TOP = KIND_STATS[HERO, HP]


def run(w: World, seconds: float) -> None:
    for _ in range(int(round(seconds * TICK_RATE))):
        w.step(DT)


def quiet() -> World:
    """Monde sans monstres ni vagues (le temps passe, rien n'attaque)."""
    return World(Settings(monsters=0, waves=0))


def hero_unit(w: World, owner: int) -> int:
    return int(w._hero_units()[owner])


def put_hero(w: World, owner: int, x: float, y: float) -> int:
    """Déplace le héros (son unité et son régiment) en (x, y), sans ordre."""
    r, u = int(w.hero_reg[owner]), hero_unit(w, owner)
    w.x[u], w.y[u] = x, y
    w.reg_cx[r], w.reg_cy[r] = w.reg_tx[r], w.reg_ty[r] = x, y
    w.reg_moving[r] = False
    return u


def kill_hero(w: World, owner: int) -> None:
    w.hp[hero_unit(w, owner)] = -1.0
    w.step(DT)


def test_every_commander_has_one_hero_at_the_start_and_after_a_restart():
    w = World(Settings(waves=20))
    for _ in range(2):
        for owner in range(OWNERS):
            r = int(w.hero_reg[owner])
            assert w.reg_hero[r] and w.reg_kind[r] == HERO and w.reg_owner[r] == owner
            assert w.reg_state[r] == REG_LINE and w.reg_files[r] == 1
            u = hero_unit(w, owner)
            assert u >= 0 and w.reg[u] == r and w.hp[u] == TOP
            x, y, _ = hero_spawn(owner)
            assert math.hypot(w.x[u] - x, w.y[u] - y) < 1 and math.hypot(x - BASE_X, y - BASE_Y) < HERO_REGEN_R
        assert int(w.reg_hero.sum()) == OWNERS
        w.restart()


def test_the_hero_does_not_count_in_the_regiment_cap():
    w = quiet()
    w.claim_commander("Alice")
    w.gold[0] = 10_000
    assert w._used_regs(0) == 6
    accepted = [w.recruit(0, 0) for _ in range(5)]
    assert accepted == [True, True, True, True, False]          # 6 + 4 = 10 = MAX_REGS_PER_OWNER (héros en plus)
    assert w.queued(0) == 4
    w.b_queue.clear()
    new = [w._new_regiment(0, 0, 900, 900 + 60 * k, 0.0) for k in range(5)]
    assert all(r >= 0 for r in new[:4]) and new[4] == -1
    used = (w.reg_state != REG_EMPTY) & (w.reg_owner == 0)
    assert int(used.sum()) == MAX_REGS_PER_OWNER + 1 and w._used_regs(0) == MAX_REGS_PER_OWNER


def test_the_hero_never_routs_and_never_panics():
    w = quiet()
    r = int(w.hero_reg[0])
    w.reg_morale[r] = 0.0
    w.reg_loss[r] = 100.0
    run(w, 1)
    assert w.reg_state[r] == REG_LINE and w.reg_morale[r] == 100.0
    # Un régiment voisin se débande : pas de panique pour le héros (et il n'en provoque pas lui-même)
    w.reg_cx[r], w.reg_cy[r] = w.reg_cx[0], w.reg_cy[0]
    w._on_rout(np.array([0]))
    assert w.reg_morale[r] == 100.0
    # Des pertes « par mort » ou de flanc ne lui coûtent rien non plus
    w.reg_morale[r] = 100.0
    u = put_hero(w, 0, 2400, 1600)
    for k in range(6):
        w._spawn(1, ORC, 2400 + 20 * math.cos(k), 1600 + 20 * math.sin(k))
    run(w, 2)
    assert w.hp[u] < TOP and w.reg_state[r] == REG_LINE and w.reg_morale[r] == 100.0


def test_respawn_delay_grows_from_15_s_at_wave_1_to_60_s_at_wave_20():
    assert hero_respawn_delay(0) == 15.0            # pause avant la vague 1 : compte comme la vague 1
    assert hero_respawn_delay(1) == 15.0
    assert hero_respawn_delay(20) == pytest.approx(60.0)
    assert hero_respawn_delay(10) == pytest.approx(15 + 9 * 45 / 19)
    assert hero_respawn_delay(25) == pytest.approx(60.0)


@pytest.mark.parametrize("wave,delay", [(1, 15.0), (20, 60.0)])
def test_a_dead_hero_keeps_its_regiment_and_respawns_at_the_hq_after_the_delay(wave, delay):
    w = quiet()
    w.claim_commander("Alice")
    w.wave = wave
    r = int(w.hero_reg[0])
    put_hero(w, 0, 2400, 1600)
    lost = w.regs_lost
    kill_hero(w, 0)
    assert w.reg_state[r] == REG_REFORM and w.reg_alive[r] == 0 and w.reg_hero[r]
    assert hero_unit(w, 0) < 0 and w.regs_lost == lost
    st = w.heroes_state()[0]
    assert st["dead"] and st["hp"] == 0 and st["respawn"] == pytest.approx(delay - DT, abs=0.1)
    assert w.order_line(0, [r], 900, 900, 900, 900) == []        # un mort ne reçoit pas d'ordre
    run(w, delay - 1)
    assert hero_unit(w, 0) < 0 and w.reg_state[r] == REG_REFORM
    run(w, 1.1)
    u = hero_unit(w, 0)
    assert u >= 0 and w.reg_state[r] == REG_LINE and w.hp[u] == pytest.approx(TOP, abs=1)
    x, y, _ = hero_spawn(0)
    assert math.hypot(w.x[u] - x, w.y[u] - y) < 10
    assert w.heroes_state()[0] == {"owner": 0, "reg": r, "hp": int(TOP), "hp_max": int(TOP), "dead": False,
                                   "respawn": 0, "level": 1}


def test_a_dead_hero_respawns_at_once_when_the_wave_is_over():
    w = World(Settings(waves=20, monsters=2000))
    w.phase, w.wave, w.wave_left = PHASE_WAVE, 5, 0
    straggler = w._spawn(1, RAT, 4700, 300)
    kill_hero(w, 1)
    assert hero_unit(w, 1) < 0 and w.heroes_state()[1]["respawn"] > 20
    w.alive[straggler] = False                       # le dernier monstre meurt : la vague est finie
    w.step(DT)
    assert w.phase == PHASE_PAUSE and hero_unit(w, 1) >= 0
    # ... et à la fin de la partie (le QG tombe)
    w.phase, w.wave = PHASE_WAVE, 6
    w._spawn(1, RAT, 4700, 300)
    kill_hero(w, 1)
    w.base_hp = 0
    w.step(DT)
    assert w.phase == PHASE_LOST and hero_unit(w, 1) >= 0


def test_the_hero_heals_near_the_hq_on_top_of_his_own_regeneration():
    w = quiet()
    w.claim_commander("Alice")                       # pas d'IA : le héros reste où on le met
    regen = w.heroes[0].stat(Stat.HP_REGEN)          # régénération permanente (étape H3) : 2 PV/s au niveau 1
    assert regen == pytest.approx(2.0)
    u = hero_unit(w, 0)
    w.hp[u] = TOP / 2
    run(w, 1)
    assert w.hp[u] == pytest.approx(TOP / 2 + HERO_REGEN * TOP + regen, rel=0.02)
    u = put_hero(w, 0, BASE_X + HERO_REGEN_R + 100, BASE_Y)
    w.hp[u] = TOP / 2
    run(w, 1)
    assert w.hp[u] == pytest.approx(TOP / 2 + regen)


def test_monsters_hurt_the_hero_and_the_hero_hurts_them():
    w = quiet()
    w.claim_commander("Alice")
    u = put_hero(w, 0, 2400, 1600)
    orc = w._spawn(1, ORC, 2420, 1600)
    gold = w.gold[0]
    run(w, 1)
    assert w.hp[u] < TOP                                         # l'orc le frappe comme un soldat
    assert w.hp[orc] < KIND_STATS[ORC, HP] - 20                  # 30 dps
    run(w, 6)
    assert w.kills == 1 and w.gold[0] > gold                     # tué : l'or revient à son commandant


def test_the_hero_is_never_reinforced_reformed_or_sent_to_the_depot():
    w = quiet()
    w.claim_commander("Alice")
    r = int(w.hero_reg[0])
    w.gold[0] = 5_000
    assert w.reinforce(0, [r]) == 0 and w.gold[0] == 5_000
    assert not w.form(0)                                         # dépôt vide : rien à reformer
    kill_hero(w, 0)
    run(w, 2)
    assert w.depot[0].sum() == 0 and w.forming[0] < 0 and w.reg_state[r] == REG_REFORM
    assert w.reg_pool[r] == 0 and not w.reg_todo[r]


def test_ai_regiments_never_use_the_hero_to_fill_a_breach():
    w = quiet()
    r = int(w.hero_reg[0])
    put_hero(w, 0, w.reg_cx[1] - 30, w.reg_cy[1])
    w.reg_morale[0] = -5.0                                       # un régiment voisin se débande
    run(w, 1)
    assert w.reg_state[0] == REG_ROUT
    assert w.reg_cover[r] == -1 and int(w.reg_cover.max()) >= 0  # quelqu'un d'autre bouche la brèche


def test_an_ai_hero_follows_behind_its_lines_and_goes_home_to_heal():
    w = quiet()
    r = int(w.hero_reg[2])
    run(w, 12)
    u = hero_unit(w, 2)
    front = (w.reg_owner == 2) & (w.reg_state == REG_LINE) & ~w.reg_hero
    mx, my = w.reg_cx[front].mean(), w.reg_cy[front].mean()
    d_mid = math.hypot(mx - BASE_X, my - BASE_Y)
    d_hero = math.hypot(w.x[u] - BASE_X, w.y[u] - BASE_Y)
    assert d_mid - 160 < d_hero < d_mid - 80                     # ~120 px derrière le milieu, côté QG
    w.hp[u] = 0.6 * TOP                                          # entamé mais pas sous la moitié : il reste
    run(w, 1)
    assert not w.hero_flee[2]
    w.hp[u] = 0.4 * TOP
    run(w, 1)
    x, y, _ = hero_spawn(2)
    assert w.hero_flee[2] and math.hypot(w.reg_tx[r] - x, w.reg_ty[r] - y) < 1
    run(w, 15)
    assert math.hypot(w.x[u] - BASE_X, w.y[u] - BASE_Y) < HERO_REGEN_R and w.hero_flee[2]
    run(w, 30)                                                   # soigné (>= 90 %) : il repart derrière ses lignes
    assert not w.hero_flee[2] and math.hypot(w.reg_tx[r] - BASE_X, w.reg_ty[r] - BASE_Y) > d_mid - 200


def test_a_players_hero_is_never_moved_by_the_ai():
    w = quiet()
    w.claim_commander("Alice")
    r = int(w.hero_reg[0])
    tx, ty = w.reg_tx[r], w.reg_ty[r]
    run(w, 5)
    assert (w.reg_tx[r], w.reg_ty[r]) == (tx, ty) and not w.reg_moving[r]


def test_the_hero_takes_no_share_of_a_drawn_line_and_walks_where_he_is_sent():
    w = quiet()
    w.claim_commander("Alice")
    r = int(w.hero_reg[0])
    regs = [0, 1]
    sent = w.order_line(0, regs + [r], 1000, 1200, 1400, 1200)
    assert sorted(sent) == sorted(regs + [r])
    assert w.reg_tfiles[r] == 1 and all(w.reg_tfiles[k] >= 10 for k in regs)
    assert w.reg_tx[r] == pytest.approx(1200) and w.reg_ty[r] > 1200     # derrière le milieu (face vers le haut)
    # Clic simple : il y va, au pas du héros
    w.order_line(0, [r], 1100, 1700, 1100, 1700)
    x0 = w.x[hero_unit(w, 0)]
    run(w, 12)
    u = hero_unit(w, 0)
    assert math.hypot(w.x[u] - 1100, w.y[u] - 1700) < 10 and w.reg_files[r] == 1 and x0 != w.x[u]


def test_game_state_lists_every_hero():
    w = quiet()
    kill_hero(w, 3)
    heroes = w.game_state()["heroes"]
    assert [h["owner"] for h in heroes] == list(range(OWNERS))
    assert [h["dead"] for h in heroes] == [False, False, False, True]
    assert heroes[0] == {"owner": 0, "reg": int(w.hero_reg[0]), "hp": int(TOP), "hp_max": int(TOP), "dead": False,
                         "respawn": 0, "level": 1}
    assert heroes[3]["hp"] == 0 and 14 < heroes[3]["respawn"] <= 15


def test_heroes_travel_in_the_binary_snapshot_alive_or_dead():
    """Format inchangé : le héros est un régiment de type 12 (1 vivant) ; mort, il reste envoyé (état 2, 0 vivant)
    et son unité disparaît du flux (le décodeur de référence le voit)."""
    w = quiet()
    c = Client()
    _, key = w.snapshot(want_key=True)
    c.apply(key)
    kill_hero(w, 1)
    delta, _ = w.snapshot()
    c.apply(delta)
    head = np.frombuffer(delta, HEADER, 1)[0]
    regs = {int(g["id"]): g for g in np.frombuffer(delta, REG_DTYPE, int(head["nreg"]), HEADER.itemsize)}
    for owner in range(OWNERS):
        g = regs[int(w.hero_reg[owner])]
        assert g["kind"] == HERO and g["owner"] == owner and g["files"] == 1
        assert (g["state"] & 3, g["alive"]) == ((REG_REFORM, 0) if owner == 1 else (REG_LINE, 1))
    assert int((c.alive & (c.kind == HERO)).sum()) == OWNERS - 1


# ---------------------------------------------------------------------------------------------- étape H3 : XP, niveaux
def fight(level: int, seconds: float = 2.0) -> tuple[float, float]:
    """Héros du commandant 0 au niveau `level`, seul au milieu de 6 orcs : (PV perdus, PV ôtés aux orcs)."""
    w = quiet()
    w.claim_commander("Alice")
    w.grant_xp(0, XP_LEVELS[level - 1])
    assert w.heroes[0].level == level
    u = put_hero(w, 0, 2400, 1600)
    orcs = [w._spawn(1, ORC, 2400 + 20 * math.cos(k), 1600 + 20 * math.sin(k)) for k in range(6)]
    hp0 = w.hp[u]
    run(w, seconds)
    dealt = sum(KIND_STATS[ORC, HP] - (w.hp[o] if w.alive[o] else 0) for o in orcs)
    return hp0 - w.hp[u], dealt


def test_xp_comes_from_the_heroes_kills_and_from_his_troops_kills():
    w = quiet()
    w.claim_commander("Alice")
    put_hero(w, 0, 2400, 1600)
    w._spawn(1, ORC, 2420, 1600)                                 # tué par le héros seul
    run(w, 8)
    assert w.kills == 1 and w.heroes[0].xp == pytest.approx(XP_BY_KIND[ORC])
    assert XP_BY_KIND[ORC] == GOLD_BY_KIND[ORC] == 5
    # Un rat devant le premier régiment du commandant 1 : ses soldats le tuent, l'XP va au héros 1
    r = 1 * 6
    w._spawn(1, RAT, w.reg_cx[r] + 25 * math.cos(w.reg_face[r]), w.reg_cy[r] + 25 * math.sin(w.reg_face[r]))
    run(w, 3)
    assert w.kills == 2 and w.heroes[1].xp == pytest.approx(XP_BY_KIND[RAT])
    assert [h.xp for h in w.heroes][2:] == [0, 0]


def test_xp_is_shared_like_gold_between_the_commanders_who_hit_the_monster():
    w = quiet()
    mon = w._spawn(1, ORC, 3000, 1600)
    a = int(np.flatnonzero(w.alive & (w.reg == 0))[0])          # un soldat du commandant 0
    b = int(np.flatnonzero(w.alive & (w.reg == 12))[0])         # un soldat du commandant 2
    c = int(np.flatnonzero(w.alive & (w.reg == 13))[0])         # un autre soldat du commandant 2
    s_target = np.full(len(w.x), -1, dtype=np.int64)
    s_target[[a, b, c]] = mon
    dead = np.zeros(len(w.x), dtype=bool)
    dead[mon] = True
    gold = w.gold.copy()
    w._share_gold(np.array([a, b, c]), s_target, dead)
    xp = np.array([h.xp for h in w.heroes])
    assert xp == pytest.approx([5 / 3, 0, 10 / 3, 0])
    assert xp == pytest.approx(w.gold - gold)                    # même partage que l'or


def test_xp_is_credited_while_the_hero_is_dead():
    w = quiet()
    w.claim_commander("Alice")
    kill_hero(w, 0)
    assert hero_unit(w, 0) < 0
    r = 0
    w._spawn(1, RAT, w.reg_cx[r] + 25 * math.cos(w.reg_face[r]), w.reg_cy[r] + 25 * math.sin(w.reg_face[r]))
    run(w, 3)
    assert w.kills == 1 and w.heroes[0].xp == pytest.approx(XP_BY_KIND[RAT]) and hero_unit(w, 0) < 0
    w.grant_xp(0, XP_LEVELS[4])                                  # mort, il monte quand même de niveau...
    assert w.heroes[0].level == 5
    run(w, 16)                                                   # ... et réapparaît avec les PV de son niveau
    u = hero_unit(w, 0)
    assert u >= 0 and w.hp[u] == pytest.approx(w.heroes[0].hp_max, abs=1) and w.heroes[0].hp_max == 900 + 4 * 60


def test_level_up_at_the_right_xp_one_talent_point_per_level_capped_at_21():
    w = quiet()
    w.claim_commander("Alice")                                   # un joueur : ses points l'attendent (l'IA dépense)
    h = w.heroes[0]
    assert (h.level, h.xp, h.points) == (1, 0, 0)
    assert w.grant_xp(0, XP_LEVELS[1] - 0.5) == 0 and h.level == 1
    assert w.grant_xp(0, 0.5) == 1 and (h.level, h.points) == (2, 1)
    assert w.grant_xp(0, XP_LEVELS[5] - h.xp) == 4 and (h.level, h.points) == (6, 5)
    assert w.grant_xp(0, 10 * XP_LEVELS[-1]) == 15 and (h.level, h.points) == (21, 20)
    assert w.grant_xp(0, 1000) == 0 and (h.level, h.points) == (21, 20)
    assert w.grant_xp(0, -50) == 0 and w.grant_xp(0, 0) == 0


def test_levelling_up_raises_max_hp_and_current_hp_by_the_same_amount():
    w = quiet()
    w.claim_commander("Alice")
    u = hero_unit(w, 0)
    w.hp[u] = 500.0
    w.grant_xp(0, XP_LEVELS[2])                                  # niveau 3 : +120 PV max
    assert w.heroes[0].hp_max == 1020 and w.hp[u] == pytest.approx(620)
    assert w.heroes_state()[0]["hp_max"] == 1020 and w.heroes_state()[0]["level"] == 3


def test_a_level_10_hero_takes_less_and_deals_more_than_a_level_1_hero():
    taken1, dealt1 = fight(1)
    taken10, dealt10 = fight(10)
    assert taken10 < taken1 * 0.9                                # armure 10 -> 23,5
    assert dealt10 > dealt1 * 1.6                                # 30 -> 52,5 dps
    # (marge de 10 % : la phase du balancement des monstres dépend de leur numéro d'unité)
    assert taken1 == pytest.approx(6 * KIND_STATS[ORC, DPS] * 2 * 100 / 110 - 2 * 2.0, rel=0.1)


def test_hero_stats_reach_the_simulation_arrays_and_others_stay_at_1():
    w = quiet()
    w.grant_xp(1, XP_LEVELS[20])
    u = hero_unit(w, 1)
    st = w.heroes[1].stats
    assert w.u_atk[u] == pytest.approx(st[Stat.ATTACK] / 30)
    assert w.u_taken[u] == pytest.approx(100 / (100 + st[Stat.ARMOR]))
    assert st[Stat.ARMOR] == 40 + 18                             # l'IA a pris « Cuir épais » 3 fois
    others = np.flatnonzero(w.alive & (w.kind != HERO))
    assert (w.u_atk[others] == 1).all() and (w.u_taken[others] == 1).all() and (w.u_speed[others] == 1).all()
    # Un modificateur de vitesse (talent, sort : plus tard) passe par le même chemin
    w.heroes[1].mods.add("test", Stat.MOVE_SPEED, mult=1.5)
    w.heroes[1].refresh()
    w._apply_hero_stats(1)
    assert w.u_speed[u] == pytest.approx(1.5) and w.reg_speed[w.hero_reg[1]] == pytest.approx(95 * 1.5 / 0.8)
    # Mort : son unité est réutilisée par un autre (multiplicateurs remis à 1)
    kill_hero(w, 1)
    i = w._spawn(1, RAT, 4000, 1600)
    assert i == u and w.u_atk[i] == w.u_taken[i] == w.u_speed[i] == 1


def test_an_ai_hero_gains_xp_too_and_progress_resets_on_restart():
    w = World(Settings(waves=20))
    w.phase, w.wave, w.wave_left = PHASE_WAVE, 3, 0
    r = 2 * 6
    w._spawn(1, ORC, w.reg_cx[r] + 15 * math.cos(w.reg_face[r]), w.reg_cy[r] + 15 * math.sin(w.reg_face[r]))
    run(w, 8)
    assert w.heroes[2].xp == pytest.approx(XP_BY_KIND[ORC])     # commandant IA
    w.grant_xp(2, XP_LEVELS[8])
    assert w.heroes[2].level == 9
    w.restart()
    assert [(h.level, h.xp, h.points) for h in w.heroes] == [(1, 0, 0)] * OWNERS
    assert w.heroes_state()[2]["hp_max"] == int(TOP) and w.hp[hero_unit(w, 2)] == TOP


def test_player_state_carries_the_private_hero_detail():
    w = quiet()
    w.claim_commander("Alice")
    w.grant_xp(0, XP_LEVELS[3] + 7)
    me = w.player_state(0)["hero"]
    assert me["level"] == 4 and me["points"] == 3 and me["xp"] == pytest.approx(XP_LEVELS[3] + 7)
    assert me["xp_level"] == XP_LEVELS[3] and me["xp_next"] == XP_LEVELS[4]
    assert me["stats"]["hp"] == 900 + 3 * 60 and me["stats"]["attack"] == 30 + 3 * 2.5
    assert me["stats"]["armor"] == 14.5 and me["stats"]["hp_regen"] == pytest.approx(2.9)
    assert me["stats"]["move_speed"] == 95 and me["stats"]["mana"] == 200 + 3 * 10        # mana : étape H4
    w.grant_xp(0, 1e9)
    top = w.player_state(0)["hero"]
    assert top["level"] == 21 and top["xp_next"] is None and top["xp_level"] == XP_LEVELS[-1]
    json.dumps(w.player_state(0))                                # sérialisable tel quel
