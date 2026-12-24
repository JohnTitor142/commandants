"""Nouveaux boss (docs/FICHES_BOSS.md), étape 1 : tirage au sort, victoire qui exige de tuer le boss final, et le
Colosse de pierre : carapace de face, dos fragile, poing coincé, éboulement sur trois régiments, démolisseur."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.content import bossattacks as ba
from app.content.bestiary import bestiary
from app.content.units import UNITS
from app.sim import (
    COLOSSUS,
    HP,
    MOTHER,
    PHASE_PAUSE,
    PHASE_WAVE,
    REG_LINE,
    SPEED,
    SWORD,
    TICK_RATE,
    WAVE_TIMEOUT,
    Settings,
    World,
)

DT = 1.0 / TICK_RATE
X, Y = 2000.0, 1300.0
FIST, ROCKS = ba.ATTACKS[COLOSSUS]


def field(waves: int = 20) -> World:
    """Partie en vague 5, champ de bataille vidé de ses soldats."""
    w = World(Settings(monsters=0, waves=waves, lobby=False))
    w.step(DT)
    w.alive[:] = False
    for r in range(len(w.reg_state)):
        if w.reg_state[r] != sim.REG_EMPTY and not w.reg_hero[r]:
            w._free_regiment(r)
    w.humans = dict.fromkeys(range(4), "test")
    w.hero_respawn[:] = 1e9
    w.phase, w.wave, w.wave_left = PHASE_WAVE, min(5, waves), 1
    w.s.monsters = 0
    return w


def boss(w: World, face: float = 0.0, cd: float = 1e9) -> int:
    b = w._spawn(1, COLOSSUS, X, Y)
    w.face[b], w.boss_cd[b] = face, cd
    return b


def squad(w: World, x: float, y: float, owner: int = 0, kind: int = SWORD) -> tuple[int, np.ndarray]:
    r = w._new_regiment(owner, kind, x, y, math.atan2(Y - y, X - x), state=REG_LINE)
    for s in range(int(w.reg_cap[r])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    return r, np.flatnonzero(w.alive & (w.reg == r))


def run(w: World, secs: float) -> None:
    for _ in range(round(secs * TICK_RATE)):
        w.step(DT)


# --- tirage, annonce, victoire
def test_the_draw_varies_but_every_game_meets_both_early_bosses():
    drawn = [sim.draw_bosses(np.random.default_rng(i)) for i in range(40)]
    assert {d[5] for d in drawn} == {(MOTHER,), (COLOSSUS,)}
    assert 8 < sum(d[15] == (sim.LICH,) for d in drawn) < 32
    for d in (d for d in drawn if d[15] != (sim.LICH,)):
        assert d[15][0] == (MOTHER if d[5] == (COLOSSUS,) else COLOSSUS)
        assert d[20] == (sim.DRAGON,)


def test_the_wave_and_its_announcement_follow_the_draw(monkeypatch):
    monkeypatch.setattr(sim, "BOSS_DRAW", True)
    kinds = set()
    for seed in range(6):
        w = World(Settings(monsters=0, waves=20, lobby=False, seed=seed))
        w.phase, w.wave = PHASE_PAUSE, 4
        w._pick_focus()
        shown = {k for s in w.incoming_state() for k, _ in s["n"] if sim.IS_BOSS[k]}
        assert shown == set(w.boss_waves[5])
        kinds |= shown
    assert kinds == {MOTHER, COLOSSUS}


def test_the_game_is_won_only_once_the_final_boss_is_dead():
    w = field(waves=5)
    w.wave_left = 0
    m = w._spawn(1, MOTHER, X, Y)                              # boss de la dernière vague (BOSS_WAVES[5])
    for _ in range(int((WAVE_TIMEOUT + 5) * TICK_RATE)):
        w.x[m], w.y[m] = X, Y
        w.step(DT)
    assert w.game_state()["final"] == [MOTHER]
    assert w.phase == PHASE_WAVE, "le délai ne fait pas gagner tant qu'il vit"
    w.alive[(w.team == 1)] = False
    run(w, 0.5)
    assert w.phase == "won"


def test_a_boss_of_an_earlier_wave_still_lets_the_pause_begin():
    w = field()
    w.wave_left = 0
    m = w._spawn(1, MOTHER, X, Y)
    for _ in range(int((WAVE_TIMEOUT + 2) * TICK_RATE)):
        w.x[m], w.y[m] = X, Y
        w.step(DT)
    assert w.phase == PHASE_PAUSE


def test_the_final_boss_besieges_the_castle_instead_of_vanishing():
    w = field(waves=5)
    m = w._spawn(1, MOTHER, w.bx + 60, w.by)
    run(w, 4)
    assert w.alive[m] and w.leaks == 0
    assert w.base_hp == pytest.approx(sim.BASE_HP - sim.BASE_DMG[MOTHER], rel=0.05)      # base_dmg toutes les 4 s
    early = field()                                             # avant la dernière vague : il entre et disparaît
    early._spawn(1, MOTHER, early.bx + 60, early.by)
    run(early, 0.5)
    assert early.leaks == 1 and early.base_hp == sim.BASE_HP - sim.BASE_DMG[MOTHER]


# --- carapace
def test_armour_by_side():
    b = ba.BODIES[COLOSSUS]
    a = np.radians([0, 80, 105, 130, 180])
    assert ba.armour(b, 0.0, np.cos(a), np.sin(a)).tolist() == [0.5, 0.5, 1.0, 1.75, 1.75]


def hurt_from(face: float, kind: int = SWORD, gap: float = 40.0) -> float:
    w = field()
    b = boss(w, face)
    squad(w, X + gap, Y, kind=kind)
    w.ks[COLOSSUS, SPEED] = 0.0
    run(w, 0.5)
    return float(w.ks[COLOSSUS, HP] - w.hp[b])


@pytest.mark.parametrize("kind,gap", [(SWORD, 40.0), (sim.ARCHER, 150.0), (sim.MAGE, 130.0)])
def test_soldiers_hurt_it_three_times_more_from_behind(kind, gap):
    front, back = hurt_from(0.0, kind, gap), hurt_from(math.pi, kind, gap)
    assert front > 0 and 2.6 < back / front < 3.9, (front, back)


def test_a_hero_spell_comes_from_where_the_hero_stands_and_a_tower_from_its_place():
    lost = {}
    for side in (1, -1):
        w = field()
        b = boss(w)
        u = w._spawn(0, sim.HERO, X + side * 200, Y, reg=sim.HERO_REGS, slot=0)
        assert w.hero_unit(0) == u
        w.hit_unit(0, b, 100.0)
        w.step(DT)
        lost[side] = w.ks[COLOSSUS, HP] - w.hp[b]
    assert lost[1] == pytest.approx(50) and lost[-1] == pytest.approx(175)


def test_scores_still_add_up_to_the_life_really_lost():
    w = field()
    b = boss(w, math.pi)
    squad(w, X + 40, Y)
    squad(w, X + 130, Y, owner=1, kind=sim.MAGE)
    run(w, 1)
    assert w.scores.dmg.sum() == pytest.approx(w.ks[COLOSSUS, HP] - w.hp[b], rel=1e-6)


# --- face, dos, attaques
def test_held_in_front_it_does_not_turn_on_those_who_go_around():
    w = field()
    b = boss(w)
    squad(w, X + 45, Y)
    squad(w, X - 40, Y, owner=1)
    run(w, 4)
    assert abs(w.face[b]) < 0.5


def test_alone_in_its_back_a_regiment_sees_it_turn_slowly():
    w = field()
    b = boss(w)
    squad(w, X - 40, Y)
    run(w, 2)
    turned = abs(w.face[b])
    assert 0.6 < turned <= 2 * ba.BODIES[COLOSSUS].turn + 0.05


def test_the_fist_roots_it_through_the_warning_and_five_seconds_more():
    w = field()
    b = boss(w, cd=0.0)
    r, men = squad(w, X + 150, Y)
    w.fx_out.clear()
    w.step(DT)
    (ann,) = [f for f in w.fx_out if f.get("t") == "aoe"]
    assert ann["shape"] == "cone" and ann["u"] == b and ann["stuck"] == 5.0 and ann["dur"] == 4.5
    at, face, hp = (w.x[b], w.y[b]), w.face[b], w.hp[men].copy()
    run(w, 4.3)
    assert (w.hp[men] == hp).all() and (w.x[b], w.y[b]) == at, "il lève les poings : ni coup, ni pas"
    run(w, 0.4)
    assert (w.hp[men] < hp).mean() > 0.6
    run(w, 4.4)
    assert (w.x[b], w.y[b]) == at and w.face[b] == face
    run(w, 1.0)
    assert (w.x[b], w.y[b]) != at


def test_the_fist_never_strikes_behind_it():
    w = field()
    boss(w, cd=0.0)
    squad(w, X - 150, Y)
    w.fx_out.clear()
    w.step(DT)
    assert not [f for f in w.fx_out if f.get("t") == "aoe"]


def test_rocks_fall_on_three_different_regiments():
    w = field()
    b = boss(w, cd=0.0)
    w.boss_n[b] = 1
    regs = [squad(w, X + dx, Y + dy, owner=o)[0] for o, (dx, dy) in
            enumerate([(200, 0), (0, 300), (-350, 0), (0, -550)])]
    w.fx_out.clear()
    w.step(DT)
    ann = [f for f in w.fx_out if f.get("t") == "aoe"]
    assert len(ann) == 3 and all(f["shape"] == "circle" and f["n"] == 3 for f in ann)
    for f, r in zip(ann, regs, strict=False):                  # les trois plus proches, au centre du régiment
        assert math.hypot(f["x"] - w.reg_cx[r], f["y"] - w.reg_cy[r]) < 25
    assert b not in w.boss_hold


def test_it_breaks_buildings_three_times_faster():
    lost = {}
    for kind in (COLOSSUS, MOTHER):
        w = field()
        b = int(np.flatnonzero(w.b_type >= 0)[0])
        w._spawn(1, kind, w.b_x[b] + 40, w.b_y[b])
        w.boss_cd.clear()
        full = float(w.b_hp[b])
        run(w, 1)
        lost[kind] = full - w.b_hp[b]
    assert lost[COLOSSUS] == pytest.approx(3 * lost[MOTHER], rel=0.05)      # mêmes dégâts de base


def test_a_reused_unit_number_is_not_rooted():
    w = field()
    b = boss(w, cd=0.0)
    squad(w, X + 150, Y)
    w.step(DT)
    assert b in w.boss_hold
    w.alive[b] = False
    w.step(DT)
    assert b not in w.boss_hold


def test_the_bestiary_tells_front_back_and_siege():
    ks = World(Settings(monsters=0)).ks
    sheet = next(s for s in bestiary(ks) if s["id"] == "colossus")
    assert sheet["body"] == {"front": 0.5, "back": 1.75, "siege": 3.0}
    assert [a["count"] for a in sheet["attacks"]] == [1, 3] and sheet["attacks"][0]["stuck"] == 5.0


def test_far_from_any_soldier_it_walks_faster():
    gone = {}
    for gap in (1200, 600):
        w = field()
        b = boss(w)
        squad(w, X, Y + gap)
        run(w, 1)
        gone[gap] = math.hypot(w.x[b] - X, w.y[b] - Y)
    assert gone[1200] == pytest.approx(ba.BODIES[COLOSSUS].march * gone[600], rel=0.1)


def test_whatever_a_boss_bites_can_strike_it_back():
    """Un boss s'arrête dès qu'il a une proie à portée : la mêlée d'en face doit l'atteindre de là."""
    melee = [k for k, u in enumerate(UNITS) if u.role in ("melee", "tank") and sim.KIND_STATS[k, sim.REACH] < 60]
    short = min(float(sim.KIND_STATS[k, sim.REACH]) for k in melee)
    for kind, body in ba.BODIES.items():
        assert float(sim.KIND_STATS[kind, sim.REACH]) <= body.size + short, UNITS[kind].id
