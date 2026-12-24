"""Socle commun des factions (23/12/2026) : tir en marche, jauges de régiment, règles enfichables."""
from dataclasses import replace

import numpy as np
import pytest

from app import sim
from app.content import gauges
from app.content.factions import RULE_IDS
from app.content.factions.base import FactionRules
from app.content.units import KIND_INDEX, KIND_SIZE, MARCH_FIRE, UNITS

DT = 1.0 / sim.TICK_RATE


def shoot(kind: str, moving: bool, secs: float = 8.0) -> tuple[float, int]:
    """(PV retirés, tirs visibles) d'un régiment de `kind` sur un orc immobile et increvable, à portée."""
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    k = KIND_INDEX[kind]
    w.alive[:] = False
    w._free_regiment(0)
    r = w._new_regiment(0, k, 1500.0, 800.0, 0.0, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[k])):
        w._spawn(0, k, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = KIND_SIZE[k]
    dist = max(90.0, w.ks[k, sim.REACH] * 0.6)
    u = w._spawn(1, sim.ORC, 1500.0 + dist, 800.0)
    w.ks[sim.ORC, [sim.SPEED, sim.DPS]] = 0.0
    w.hp[u] = 1e9
    w.reg_speed[r] = 0.0                                          # « en marche » sur place : la distance ne change pas
    shots = 0
    for _ in range(round(secs / DT)):
        w.reg_moving[r] = moving
        w.reg_tx[r] = 1500.0 + (400.0 if moving else 0.0)
        w.step(DT)
        shots += sum(len(b) for b in w._shots)
        w._shots = []
    return 1e9 - float(w.hp[u]), shots


@pytest.mark.parametrize("kind, share", [("archer", 0.5), ("mage", 0.5), ("smg", 1.0), ("horsearcher", 1.0),
                                         ("hmg", 0.0), ("ballista", 0.0)])
def test_marching_shooters_fire_less(kind, share):
    still, marching = shoot(kind, False), shoot(kind, True)
    assert still[0] > 0 and still[1] > 0
    assert marching[0] == pytest.approx(share * still[0], rel=0.05)
    assert marching[1] == pytest.approx(share * still[1], rel=0.3)          # ce qu'on voit suit ce qui blesse


def test_melee_and_heroes_are_not_slowed_by_the_march():
    for k, u in enumerate(UNITS):
        if u.role != "ranged":
            assert MARCH_FIRE[k] == 1.0, u.id


def test_registry_of_gauges_is_valid():
    assert gauges.validate() == []
    bad = replace(gauges.GAUGES[0], at=(5.0, 5.0, 22.0), labels=("a",), atk=(1.0,))
    assert len(gauges.validate((bad,))) == 3
    assert len(set(RULE_IDS)) == len(RULE_IDS)


class Probe(FactionRules):
    """Règle d'essai : double les dégâts du régiment 0, rend muet le régiment `mute`."""
    id = "probe"
    mute, dead, seen = -1, 0, None

    def update(self, dt):
        self.w.f_atk[0] *= 2.0
        if self.mute >= 0:
            self.w.f_fire[self.mute] = 0.0

    def kills(self, atk, s_target, dead):
        self.dead += int(dead.sum())

    def ability(self, r, a, x, y):
        self.seen = (r, a.id, x, y)
        return {"hello": 1}

    def state(self):
        return {"probe": self.dead}


def test_a_rule_multiplies_factors_kills_and_abilities(monkeypatch):
    monkeypatch.setattr(sim, "FACTION_RULES", (*sim.FACTION_RULES, Probe))
    w = sim.World(sim.Settings(monsters=0))
    rule = w.rules["probe"]
    w.step(DT)
    w.step(DT)
    assert w.f_atk[0] == 2.0 and w.f_atk[1] == 1.0                            # remis à 1 à chaque pas, pas cumulé
    w.hp[w._spawn(1, sim.RAT, 2000.0, 300.0)] = 0.0
    w.step(DT)
    assert rule.dead == 1 and w.game_state()["probe"] == 1
    w.restart()
    assert w.rules["probe"] is not rule                                       # une partie neuve, une règle neuve


def test_a_rule_can_run_an_aimed_ability(monkeypatch):
    monkeypatch.setattr(sim, "FACTION_RULES", (*sim.FACTION_RULES, Probe))
    a = replace(sim.KIND_ABILITIES[sim.ENGINEER][0], id="essai", rule="probe", wall=0, radius=80.0)
    monkeypatch.setattr(sim, "KIND_ABILITIES", [(a,) if k == sim.SWORD else v
                                               for k, v in enumerate(sim.KIND_ABILITIES)])
    w = sim.World(sim.Settings(monsters=0))
    assert w.claim_commander("joueur") == 0
    r = int(np.flatnonzero((w.reg_kind == sim.SWORD) & (w.reg_owner == 0) & (w.reg_state == sim.REG_LINE))[0])
    assert w.use_ability(0, [r], 0) == 0                                      # compétence visée : il faut un point
    assert w.use_ability(0, [r], 0, 100.0, 200.0) == 1
    assert w.rules["probe"].seen == (r, "essai", 100.0, 200.0) and w.fx_out[-1]["hello"] == 1
    assert w.static_info()["abilities"][sim.SWORD][0]["radius"] == 80.0
