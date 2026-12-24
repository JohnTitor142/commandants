"""Registre des héros : identifiant -> `HeroDef`. Ajouter un héros = un fichier dans ce dossier + une ligne ici ; ni
le protocole ni sim.py ne changent (docs/HEROES_DESIGN.md § 2)."""
from __future__ import annotations

from .base import MAX_LEVEL, XP_LEVELS, HeroDef, level_for
from .basile import BASILE
from .boutefeu import BOUTEFEU
from .dracula import DRACULA
from .drake import DRAKE
from .gambler import GAMBLER
from .helior import HELIOR
from .paladin import PALADIN
from .taiko import TAIKO

HEROES: dict[str, HeroDef] = {h.id: h for h in (PALADIN, TAIKO, GAMBLER, DRAKE, BOUTEFEU, BASILE, HELIOR,
                                         DRACULA)}
DEFAULT_HERO = PALADIN.id

__all__ = ["BASILE", "BOUTEFEU", "DEFAULT_HERO", "DRACULA",
           "DRAKE", "GAMBLER", "HELIOR", "HEROES", "MAX_LEVEL", "PALADIN", "TAIKO", "XP_LEVELS",
           "HeroDef", "level_for"]
