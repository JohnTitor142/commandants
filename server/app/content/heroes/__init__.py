"""Registre des héros : identifiant -> `HeroDef`. Ajouter un héros = un fichier dans ce dossier + une ligne ici ; ni
le protocole ni sim.py ne changent (docs/HEROES_DESIGN.md § 2)."""
from __future__ import annotations

from .base import MAX_LEVEL, XP_LEVELS, HeroDef, level_for
from .socle import SOCLE
from .taiko import TAIKO

HEROES: dict[str, HeroDef] = {h.id: h for h in (SOCLE, TAIKO)}
DEFAULT_HERO = SOCLE.id

__all__ = ["DEFAULT_HERO", "HEROES", "MAX_LEVEL", "SOCLE", "TAIKO", "XP_LEVELS", "HeroDef", "level_for"]
