"""Sorts des héros (étape H4) : données valides, lancement (mana, recharge, niveau, portée, vie), effets (dégâts de
zone avec or et XP au lanceur, ralliement, bond, effet retardé), régénération du mana, héros IA, message `cast`."""
from __future__ import annotations

import math

import pytest

from app.content.spells import validate
from app.content.units import GOLD_BY_KIND, XP_BY_KIND
from app.models import client_msg
from app.sim import HP, KIND_STATS, ORC, PHASE_LOBBY, RAT, World
from tests.classic_hero import CLASSIC, CLASSIC_SPELLS, classic
from tests.test_hero import DT, hero_unit, put_hero, quiet, run

WHIRL, RALLY, LEAP, SMITE = range(4)


def ready(w: World, owner: int = 0, x: float = 2400, y: float = 1600) -> int:
    w.claim_commander("Alice")
    classic(w, owner)
    return put_hero(w, owner, x, y)


def test_spell_data_is_valid():
    assert validate(CLASSIC_SPELLS) == []
    assert len(CLASSIC.spells) == 4 and [s.id for s in CLASSIC.spells] == ["whirl", "rally", "leap", "smite"]


def test_whirl_kills_monsters_around_and_credits_the_caster():
    w = quiet()
    u = ready(w)
    rats = [w._spawn(1, RAT, 2400 + 60 * math.cos(k), 1600 + 60 * math.sin(k)) for k in range(6)]
    far = w._spawn(1, RAT, 2700, 1600)
    gold, xp, mana = w.gold[0], w.heroes[0].xp, w.heroes[0].mana
    fx = w.cast(0, WHIRL)
    assert fx and fx["spell"] == "whirl" and (fx["x"], fx["y"]) == (2400, 1600)
    w.step(DT)
    assert not any(w.alive[r] for r in rats) and w.alive[far]
    assert w.gold[0] == pytest.approx(gold + 6 * GOLD_BY_KIND[RAT])
    assert w.heroes[0].xp == pytest.approx(xp + 6 * XP_BY_KIND[RAT])
    assert w.heroes[0].mana == pytest.approx(mana - CLASSIC.spells[WHIRL].mana, abs=1)
    assert w.alive[u]


def test_cooldown_mana_level_and_death_refuse_a_cast():
    w = quiet()
    u = ready(w)
    assert w.cast(0, WHIRL) is not None
    assert w.cast(0, WHIRL) is None                               # en recharge
    run(w, CLASSIC.spells[WHIRL].cooldown + 0.1)
    w.heroes[0].mana = 10
    assert w.cast(0, WHIRL) is None                               # pas assez de mana
    w.heroes[0].mana = 500
    assert w.cast(0, SMITE, 2500, 1600) is None                   # niveau 6 requis
    w.grant_xp(0, 1000)
    assert w.heroes[0].level >= 6 and w.cast(0, SMITE, 2500, 1600) is not None
    w.hp[u] = -1
    w.step(DT)
    assert hero_unit(w, 0) < 0 and w.cast(0, RALLY) is None       # mort
    w.phase = PHASE_LOBBY
    assert w.cast(1, RALLY) is None                               # pas pendant le salon


def test_smite_lands_after_its_delay():
    w = quiet()
    ready(w)
    w.grant_xp(0, 1000)
    orc = w._spawn(1, ORC, 2800, 1600)
    w.hp[orc] = 300                                               # < dégâts de la frappe au niveau 6+
    assert w.cast(0, SMITE, 2800, 1600)["delay"] == pytest.approx(1.0)
    run(w, 0.8)
    assert w.alive[orc] and w.kills == 0
    run(w, 0.4)
    assert w.kills == 1                                           # (sa place peut déjà resservir à une recrue)


def test_point_spells_are_clamped_to_their_range():
    w = quiet()
    ready(w)
    fx = w.cast(0, LEAP, 2400, 1600 - 1000)                       # vers le haut (case libre à 300 px)
    assert fx["y"] == pytest.approx(1600 - CLASSIC.spells[LEAP].range, abs=1) and fx["x"] == 2400
    w.step(DT)
    u = hero_unit(w, 0)
    assert w.y[u] == pytest.approx(1600 - CLASSIC.spells[LEAP].range, abs=5)   # il a sauté au bout de sa portée


def test_leap_into_an_obstacle_is_refused():
    w = quiet()
    ready(w)
    cx, cy = (int(v) for v in zip(*w.blocked.nonzero(), strict=True).__next__())
    x, y = cx * 32 + 16, cy * 32 + 16
    put_hero(w, 0, x - 200, y)
    w.heroes[0].mana = 500
    assert w.cast(0, LEAP, x, y) is None


def test_rally_restores_morale_and_regenerates_nearby_regiments():
    """Le moral revient tout de suite ; les PV reviennent PEU À PEU (25 % en 8 s), visibles dans game.buffs."""
    w = quiet()
    ready(w)
    w.step(DT)
    near = [r for r in range(len(w.reg_state)) if w.reg_owner[r] == 0 and w.reg_alive[r] > 0 and not w.reg_hero[r]][0]
    u = hero_unit(w, 0)
    put_hero(w, 0, float(w.reg_cx[near]), float(w.reg_cy[near]) + 40)
    w.reg_morale[near] = 30
    sold = [i for i in range(len(w.alive)) if w.alive[i] and w.reg[i] == near]
    top = KIND_STATS[w.kind[sold[0]], HP]
    w.hp[sold] = top / 2
    assert w.cast(0, RALLY) is not None
    assert w.reg_morale[near] == pytest.approx(65)
    assert w.hp[sold[0]] == pytest.approx(top * 0.5)                 # rien d'instantané
    assert w.buffs_state()[near][3] == pytest.approx(8.0)
    w.u_taken[:] = 0.0                                               # (aucun dégât pendant la mesure)
    for _ in range(int(4 / DT)):
        w._update_regen(DT)
    assert w.hp[sold[0]] == pytest.approx(top * 0.625, rel=1e-3)     # moitié du soin à mi-chemin
    for _ in range(int(5 / DT)):
        w._update_regen(DT)
    assert w.hp[sold[0]] == pytest.approx(top * 0.75, rel=1e-3)      # puis plus rien
    assert near not in w.buffs_state()
    assert u >= 0


def test_mana_regenerates_and_is_full_at_respawn():
    w = quiet()
    u = ready(w)
    h = w.heroes[0]
    h.mana = 0
    run(w, 2)
    assert 4 < h.mana < 10                                        # 3 mana/s au niveau 1, loin du QG
    w.hp[u] = -1
    w.step(DT)
    w._revive_heroes()
    assert h.mana == pytest.approx(h.mana_max)


def test_private_state_lists_the_spells_with_cooldowns():
    w = quiet()
    ready(w)
    w.cast(0, WHIRL)
    st = w.player_state(0)["hero"]
    assert st["mana_max"] == 200 and len(st["spells"]) == 4
    assert st["spells"][WHIRL]["cd_left"] == pytest.approx(CLASSIC.spells[WHIRL].cooldown, abs=0.1)
    assert st["spells"][SMITE]["level"] == 6 and st["spells"][LEAP]["target"] == "point"


def test_ai_hero_whirls_when_surrounded():
    w = quiet()
    classic(w, 1)
    u = put_hero(w, 1, 2400, 1600)
    for k in range(8):
        w._spawn(1, RAT, 2400 + 50 * math.cos(k), 1600 + 50 * math.sin(k))
    w._hero_ai_spells(1, u)
    assert w.heroes[1].cooldowns[WHIRL] > 0


def test_cast_message_is_validated():
    assert client_msg.validate_python({"t": "cast", "slot": 2, "x": 10, "y": 20}).slot == 2
    assert client_msg.validate_python({"t": "cast", "slot": 0}).x is None
    for bad in ({"t": "cast", "slot": 4}, {"t": "cast", "slot": -1}, {"t": "cast", "slot": 0, "x": float("nan")}):
        with pytest.raises(ValueError):
            client_msg.validate_python(bad)
