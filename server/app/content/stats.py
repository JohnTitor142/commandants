"""Statistiques des héros (étape H3) : liste des statistiques, valeurs de base qui grandissent avec le niveau, et
RÉSOLVEUR de modificateurs.

Valeur finale d'une statistique = `(base(niveau) + somme des bonus fixes) x produit des multiplicateurs`, calculée en
UN seul endroit (`Modifiers.apply`). Talents, sorts et effets temporaires n'écrivent jamais une statistique : ils
ajoutent des MODIFICATEURS, chacun avec sa `source` (texte : "talent:force", "sort:cri"…), pour pouvoir les retirer
d'un coup (`remove(source)`). Module pur (aucune dépendance au monde), testé par tests/test_stats.py.

Liste ouverte : ajouter une `Stat` ne demande rien d'autre (une statistique absente d'un `Stats` vaut 0).
"""
from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum


class Stat(StrEnum):
    """Une statistique ; la valeur (texte court) sert de nom dans les messages envoyés au client."""
    HP = "hp"                          # PV max
    HP_REGEN = "hp_regen"              # PV regagnés par seconde (partout, en plus du soin près du QG)
    ATTACK = "attack"                  # dégâts par seconde (dps)
    ARMOR = "armor"                    # dégâts reçus x 100 / (100 + armure)
    MAGIC_RESIST = "magic_resist"
    RANGE = "range"                    # px
    ATTACK_SPEED = "attack_speed"      # coups par seconde (pas encore lu : les dégâts sont continus)
    MOVE_SPEED = "move_speed"          # px/s
    CRIT_CHANCE = "crit_chance"        # 0..1
    CRIT_DAMAGE = "crit_damage"        # multiplicateur d'un coup critique
    MANA = "mana"
    MANA_REGEN = "mana_regen"          # par seconde
    COOLDOWN_REDUCTION = "cdr"         # 0..1
    LIFESTEAL = "lifesteal"            # part des dégâts infligés rendue en PV
    AURA_RADIUS = "aura_radius"        # px : aura de commandement sur les troupes proches...
    AURA_POWER = "aura_power"          # ... et sa puissance


class Stats:
    """Statistiques d'un héros : pour chacune, une valeur au niveau 1 et une croissance par niveau.

        Stats({Stat.HP: (900, 60), Stat.MOVE_SPEED: 95})   # 900 PV +60 par niveau ; vitesse fixe
    """

    def __init__(self, values: Mapping[Stat, float | tuple[float, float]]) -> None:
        self._v: dict[Stat, tuple[float, float]] = {}
        for stat, v in values.items():
            base, growth = (v, 0.0) if isinstance(v, (int, float)) else v
            self._v[Stat(stat)] = (float(base), float(growth))

    def base(self, stat: Stat, level: int) -> float:
        """Valeur de base au niveau `level` (1 = départ) : base + croissance x (niveau - 1) ; 0 si absente."""
        base, growth = self._v.get(stat, (0.0, 0.0))
        return base + growth * (level - 1)

    def growth(self, stat: Stat) -> float:
        return self._v.get(stat, (0.0, 0.0))[1]

    def __contains__(self, stat: Stat) -> bool:
        return stat in self._v


class Modifiers:
    """Modificateurs actifs d'un héros. Chacun : (source, statistique, bonus fixe, multiplicateur)."""

    def __init__(self) -> None:
        self._mods: list[tuple[str, Stat, float, float]] = []

    def add(self, source: str, stat: Stat, flat: float = 0.0, mult: float = 1.0) -> None:
        """Ajoute un bonus fixe et / ou un multiplicateur à une statistique. Une même source peut en poser plusieurs
        (sur une ou plusieurs statistiques) : `remove(source)` les retire tous."""
        if not source:
            raise ValueError("un modificateur doit avoir une source (pour pouvoir le retirer)")
        self._mods.append((source, Stat(stat), float(flat), float(mult)))

    def remove(self, source: str) -> int:
        """Retire tous les modificateurs de cette source ; renvoie combien ont été retirés."""
        before = len(self._mods)
        self._mods = [m for m in self._mods if m[0] != source]
        return before - len(self._mods)

    def clear(self) -> None:
        self._mods.clear()

    def sources(self) -> list[str]:
        return list(dict.fromkeys(m[0] for m in self._mods))

    def apply(self, stat: Stat, base: float) -> float:
        """LE calcul d'une valeur finale : (base + somme des bonus fixes) x produit des multiplicateurs. L'ordre dans
        lequel les modificateurs ont été ajoutés ne compte pas."""
        flat, mult = 0.0, 1.0
        for _, s, f, m in self._mods:
            if s == stat:
                flat += f
                mult *= m
        return (base + flat) * mult


def resolve(stats: Stats, level: int, mods: Modifiers) -> dict[Stat, float]:
    """Toutes les statistiques résolues (valeur finale) au niveau donné."""
    return {s: mods.apply(s, stats.base(s, level)) for s in Stat}
