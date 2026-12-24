"""Sorts des héros (étape H4) : données. Un `SpellDef` décrit le lancement (cible, mana, recharge, portée, rayon,
délai, niveau requis) et son effet, composé de BRIQUES génériques appliquées dans l'ordre par la simulation
(`World._apply_spell`). Un sort vraiment original sera une brique dédiée dans le fichier de son héros.

Briques :
- `Dash`    : le héros saute au point visé (case praticable, sinon le sort est refusé) ;
- `Damage`  : dégâts aux monstres dans le rayon du sort, autour du point visé (ou du héros pour un sort sans cible) ;
              montant = `amount + per_level x (niveau - 1)` ; l'or et l'XP des monstres tués vont au lanceur ;
- `Rally`   : régiments alliés (tous les commandants) dans le rayon : + moral (jusqu'au max) et soin des soldats
              (part de leurs PV max de type) ;
- `Play`    : lance la MÉCANIQUE du héros (content/mechanics.py) dans un mode (ex. le mini-jeu de rythme du Taiko) ;
              `power` multiplie l'effet de ce mode (les talents l'augmentent).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Target = Literal["none", "point"]


@dataclass(frozen=True)
class Dash:
    pass


@dataclass(frozen=True)
class Damage:
    amount: float
    per_level: float = 0.0

    def at(self, level: int) -> float:
        return self.amount + self.per_level * (level - 1)


@dataclass(frozen=True)
class Rally:
    morale: float          # points de moral rendus (max 100 pour un régiment ordinaire)
    heal: float            # part des PV max du type rendue à chaque soldat (0..1), PEU À PEU pendant `duration`
    duration: float = 8.0  # s de régénération (le moral, lui, est rendu tout de suite)


@dataclass(frozen=True)
class Play:
    mode: str              # nom du mode, compris par la mécanique du héros
    power: float = 1.0     # multiplicateur de l'effet du mode (SpellBonus.damage s'y ajoute)


Effect = Dash | Damage | Rally | Play


@dataclass(frozen=True)
class SpellDef:
    id: str
    name: str
    desc: str
    target: Target
    mana: float
    cooldown: float                 # s
    radius: float                   # px : zone de l'effet
    range: float = 0.0              # px : distance max du point visé (sorts « point »)
    delay: float = 0.0              # s entre le lancement et l'effet (zone annoncée au sol en attendant)
    level: int = 1                  # niveau du héros requis
    effects: tuple[Effect, ...] = ()


def validate(spells: tuple[SpellDef, ...]) -> list[str]:
    """Erreurs de données (liste vide si tout va bien) : vérifiées par les tests."""
    errors = []
    if len({s.id for s in spells}) != len(spells):
        errors.append("identifiants de sorts en double")
    for s in spells:
        if s.mana < 0 or s.cooldown <= 0 or s.radius <= 0 or s.delay < 0 or s.level < 1:
            errors.append(f"{s.id} : valeurs invalides")
        if s.target == "point" and s.range <= 0:
            errors.append(f"{s.id} : un sort ciblé doit avoir une portée")
        if any(isinstance(e, Dash) for e in s.effects) and (s.target != "point" or s.delay):
            errors.append(f"{s.id} : un bond vise un point, sans délai")
        if not s.effects:
            errors.append(f"{s.id} : aucun effet")
    return errors
