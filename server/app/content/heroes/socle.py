"""Le héros « socle » : le héros de base, sans mécanique spéciale (celui des commandants IA)."""
from __future__ import annotations

from ..spells import SOCLE_SPELLS
from ..stats import Stat, Stats
from ..talents import SOCLE_AI_ORDER, SOCLE_TALENTS
from .base import HeroDef

SOCLE = HeroDef("socle", "Héros", Stats({
    Stat.HP: (900.0, 60.0),            # PV max : 900 au niveau 1, 2 100 au niveau 21
    Stat.HP_REGEN: (2.0, 0.3),         # PV/s partout (le soin près du QG s'y ajoute)
    Stat.ATTACK: (30.0, 2.5),          # dps : 30 -> 80
    Stat.ARMOR: (10.0, 1.5),           # 10 -> 40 : dégâts reçus x 0,91 -> x 0,71
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (200.0, 10.0),          # 200 -> 400
    Stat.MANA_REGEN: (3.0, 0.2),       # mana/s : 3 -> 7 (le soin près du QG rend aussi du mana)
}), SOCLE_SPELLS, SOCLE_TALENTS, SOCLE_AI_ORDER,
   desc="Guerrier, chef et mage à la fois : tourbillon, cri de ralliement, bond, frappe céleste.", role="Polyvalent")
