"""Compétences de troupe (étape H6, 2e moitié) : effets temporaires et morale, recharges, droits de lancer."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from app import sim
from app.content import abilities
from app.content.halls import HALLS
from app.content.units import KIND_ABILITIES, UNITS
from app.models import client_msg
from app.sim import MAGE, REG_LINE, REG_ROUT, SPEAR, SWORD, TICK_RATE, Settings, World

DT = 1.0 / TICK_RATE


def run(w: World, seconds: float) -> None:
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def world() -> World:
    w = World(Settings(monsters=0))
    w.step(DT)
    return w


def reg_of(w: World, kind: int, owner: int = 0) -> int:
    return int(np.flatnonzero((w.reg_owner == owner) & (w.reg_kind == kind) & (w.reg_state == REG_LINE))[0])


def test_the_data_is_valid_and_every_troop_has_abilities():
    assert abilities.validate() == []
    recruited = {k for h in HALLS for k in h.tiers}             # les types réservés ou retirés n'en ont pas toujours
    for u, ab in zip(UNITS, KIND_ABILITIES, strict=True):
        assert len(ab) == 1 if u.id in recruited else len(ab) <= (u.role not in ("monster", "hero", "worker")), u.id
    ids = [a.id for ab in KIND_ABILITIES for a in ab]
    assert len(set(ids)) == len(ids)                            # chaque troupe a la sienne : aucune en commun


def test_bulwark_halves_damage_taken_then_ends():
    w = world()
    r = reg_of(w, SWORD)
    soldiers = np.flatnonzero(w.alive & (w.reg == r))
    assert w.use_ability(0, [r], 0) == 1
    run(w, 0.2)
    assert (w.u_taken[soldiers] == 0.5).all() and (w.u_atk[soldiers] == 1).all()
    other = np.flatnonzero(w.alive & (w.reg != r) & (w.team == 0) & ~w.reg_hero[w.reg])
    assert (w.u_taken[other] == 1).all()                        # les autres régiments ne sont pas touchés
    run(w, 8.5)
    assert (w.u_taken[soldiers] == 1).all() and w.reg_buff[r] == 0


def test_every_ability_used_is_announced_to_all_for_its_effect():
    """Message `fx` « ability » (diffusé) : le client y joue l'animation et le son de la compétence."""
    w = world()
    r = reg_of(w, SWORD)
    w.fx_out.clear()
    assert w.use_ability(0, [r], 0) == 1 and w.use_ability(0, [r], 1) == 0
    got = [(m["spell"], m["ability"], m["reg"]) for m in w.fx_out]
    assert got == [("ability", "bulwark", r)]
    w.fx_out.clear()
    assert w.use_ability(0, [r], 0) == 0 and w.fx_out == []        # refusée (recharge) : rien


def test_heroes_keep_their_own_multipliers():
    w = world()
    hero_unit = int(w.reg_unit(int(w.hero_reg[0])))
    w.u_taken[hero_unit] = 0.7
    w.use_ability(0, [reg_of(w, SWORD)], 0)
    run(w, 1)
    assert w.u_taken[hero_unit] == pytest.approx(0.7)


def test_cooldown_and_one_timed_effect_at_a_time():
    w = world()
    r = reg_of(w, SWORD)
    assert w.use_ability(0, [r], 0) == 1
    assert w.use_ability(0, [r], 0) == 0                        # en recharge
    run(w, 9)                                                   # effet fini (8 s), recharge pas finie (40 s)
    assert w.use_ability(0, [r], 0) == 0
    run(w, 32)
    assert w.use_ability(0, [r], 0) == 1
    w.reg_cd[r, 0] = 0
    assert w.use_ability(0, [r], 0) == 0                        # rechargée, mais l'effet précédent court encore


def test_an_ability_can_give_morale_up_to_the_maximum(monkeypatch):
    cheer = replace(sim.KIND_ABILITIES[SWORD][0], id="essai", taken=1.0, morale=20)      # (plus aucune troupe n'en a)
    monkeypatch.setattr(sim, "KIND_ABILITIES", [(cheer,) if k == SWORD else v
                                               for k, v in enumerate(sim.KIND_ABILITIES)])
    w = world()
    r = reg_of(w, SWORD)
    for before, after in ((50, 70), (w.reg_max_morale[r] - 5, w.reg_max_morale[r])):
        w.reg_morale[r], w.reg_cd[r, 0], w.reg_buff[r] = before, 0, 0
        assert w.use_ability(0, [r], 0) == 1
        assert w.reg_morale[r] == after


def test_only_my_lined_up_non_hero_regiments_with_that_ability_can_cast():
    w = world()
    r = reg_of(w, SWORD)
    assert w.use_ability(1, [r], 0) == 0                        # pas à ce commandant
    assert w.use_ability(0, [int(w.hero_reg[0])], 0) == 0       # pas un héros
    assert w.use_ability(0, [r], 2) == 0 and w.use_ability(0, [r], 9) == 0      # case sans compétence
    assert w.use_ability(0, [999, -1], 0) == 0
    w.reg_state[r] = REG_ROUT
    assert w.use_ability(0, [r], 0) == 0                        # pas en déroute
    w.reg_state[r] = REG_LINE
    w.reg_mixed[r] = True
    assert w.use_ability(0, [r], 0) == 0 and w.use_ability(0, [r], 1) == 0      # un mixte : aucune


def test_one_message_launches_several_regiments():
    w = world()
    rs = [reg_of(w, SWORD, 0), reg_of(w, MAGE, 0)]
    assert w.use_ability(0, rs, 0) == 2
    assert w.reg_mul[rs[1]][0] == 2.5 and w.reg_mul[rs[0]][1] == 0.5


def test_a_recruit_who_joins_during_the_effect_gets_it_too():
    w = world()
    r = reg_of(w, SWORD)
    w.use_ability(0, [r], 0)
    run(w, 0.2)
    new = w._spawn(0, SWORD, float(w.reg_cx[r]), float(w.reg_cy[r]), reg=r, slot=39)
    assert w.u_taken[new] == 1
    run(w, 0.2)
    assert w.u_taken[new] == 0.5


def test_gallop_makes_the_regiment_march_faster():
    def distance(cast: bool) -> float:
        w = world()
        r = reg_of(w, SWORD)
        w.reg_kind[r] = 8                                       # cavaliers (pas dans l'armée de départ)
        if cast:
            w.use_ability(0, [r], 0)
        x0 = float(w.reg_cx[r])
        w.order_line(0, [r], x0 - 600, float(w.reg_cy[r]), x0 - 600, float(w.reg_cy[r]) + 160)
        run(w, 3)
        return abs(float(w.reg_cx[r]) - x0)
    assert distance(True) > distance(False) * 1.3


def test_abilities_are_refused_outside_a_game():
    w = World(Settings(monsters=0, lobby=True))
    w.claim_commander("Anne")
    assert w.use_ability(0, [0], 0) == 0


def test_private_and_static_state():
    w = world()
    r = reg_of(w, SWORD)
    assert w.player_state(0)["abil"] == {}
    w.use_ability(0, [r], 0)
    st = w.player_state(0)["abil"]
    assert st[r] == [40.0, 0.0, 0.0, 0.0, 8.0]
    assert w.player_state(1)["abil"] == {}
    ab = w.static_info()["abilities"]
    assert len(ab) == len(UNITS) and ab[SWORD][0]["id"] == "bulwark" and ab[4] == []


def test_ability_message_is_validated():
    ok = client_msg.validate_python({"t": "ability", "regs": [0, 3], "slot": 1})
    assert ok.slot == 1 and ok.regs == [0, 3]
    for bad in ({"t": "ability", "regs": [], "slot": 0}, {"t": "ability", "regs": [0], "slot": 4},
                {"t": "ability", "regs": [300], "slot": 0}, {"t": "ability", "regs": [0]}):
        with pytest.raises(ValueError):
            client_msg.validate_python(bad)


def test_ai_uses_abilities_only_when_monsters_are_close():
    from app.sim import GOBLIN, PHASE_WAVE
    w = world()
    w.phase = PHASE_WAVE
    r = reg_of(w, SWORD)
    w._ai_abilities(np.ones(len(w.reg_state), dtype=bool) & (w.reg_state == REG_LINE))
    assert w.reg_cd[r, 0] == 0                                  # aucun monstre : rien
    for k in range(12):
        w._spawn(1, GOBLIN, float(w.reg_cx[r]) + 10 * k, float(w.reg_cy[r]))
    w._ai_abilities(w.reg_state == REG_LINE)
    assert w.reg_cd[r, 0] > 0 and w.reg_buff[r] > 0             # Rempart lancé


def test_active_effects_are_public_in_the_game_state():
    w = world()
    assert w.game_state()["buffs"] == {}
    r = reg_of(w, SWORD)
    w.use_ability(0, [r], 0)
    assert w.game_state()["buffs"] == {r: [1.0, 0.5, 1.0, 0.0],
                                       reg_of(w, SPEAR): [1.0, 0.75, 1.0, 0.0]}     # lanciers liés : la moitié
    run(w, 9)
    assert w.game_state()["buffs"] == {}
