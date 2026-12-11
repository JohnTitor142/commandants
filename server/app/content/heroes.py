"""Héros : données (étape H3). Un `HeroDef` = statistiques de base et croissance par niveau ; la courbe d'XP est
commune à tous les héros.

Un seul héros pour l'instant, le « socle » (sorts : content/spells.py ; talents : content/talents.py ; un fichier par
héros : plus tard, voir docs/HEROES_DESIGN.md § 3). Ses valeurs au niveau 1 (PV, attaque, vitesse, portée) sont celles
du type d'unité `hero` de content/units.py (vérifié par tests/test_stats.py).
"""
from __future__ import annotations

from dataclasses import dataclass

from .spells import SOCLE_SPELLS, SpellDef
from .stats import Stat, Stats
from .talents import SOCLE_AI_ORDER, SOCLE_TALENTS, TalentNode

MAX_LEVEL = 21                 # 1 point de talent par niveau gagné : 20 points au niveau 21


@dataclass(frozen=True)
class HeroDef:
    id: str
    name: str
    stats: Stats
    spells: tuple[SpellDef, ...] = ()   # 4 sorts (étape H4), dans l'ordre des touches
    talents: tuple[TalentNode, ...] = ()  # arbre de talents (étape H5, content/talents.py)
    ai_talents: tuple[str, ...] = ()      # ordre d'achat des talents par un héros IA (un identifiant par rang)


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
}), SOCLE_SPELLS, SOCLE_TALENTS, SOCLE_AI_ORDER)

# XP CUMULÉE nécessaire pour atteindre chaque niveau (XP_LEVELS[n - 1] = niveau n ; le niveau 1 = 0). Calibrée le
# 12/12/2026 sur 3 parties IA complètes (tools.bench --waves 20, graines 1 à 3) : l'XP gagnée par vague suit de très
# près celle des monstres de la vague (wave_plan, ~98 % des monstres tués sont crédités). Un commandant MOYEN gagne
# ~1,3 niveau par vague et atteint le niveau 21 à la fin de la vague 16 (détail : docs/HEROES_DESIGN.md § 7).
# Forme : ~ 48,7 x (n - 1) + 24,8 x (n - 1)², arrondie à la dizaine (écarts réguliers : 70, 130, 170 … 1 020).
XP_LEVELS: tuple[float, ...] = (
    0, 70, 200, 370, 590, 860, 1180, 1550, 1970, 2440,
    2960, 3530, 4150, 4820, 5530, 6300, 7120, 7980, 8900, 9860, 10880,
)


def level_for(xp: float) -> int:
    """Niveau atteint avec cette XP cumulée (1 à MAX_LEVEL)."""
    lvl = 1
    while lvl < MAX_LEVEL and xp >= XP_LEVELS[lvl]:
        lvl += 1
    return lvl
