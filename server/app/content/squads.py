"""ESCOUADES de l'armée moderne (23/12/2026, docs/FICHES_FACTIONS.md) : données pures. Une escouade est un régiment à
COMPOSITION FIXE, de plusieurs types de soldats. Son type « porteur » (`lead`) est le type du régiment partout
ailleurs : caserne, file de recrutement, prix (`UnitDef.cost`), effectif (`UnitDef.size`), portrait, compétence, jauge.
Ce n'est PAS un régiment mixte : aucun malus.

Une escouade = une ligne de SQUADS ; l'ordre de `men` est celui des rangs (le premier à gauche du premier rang).
"""
from __future__ import annotations

from dataclasses import dataclass

from .units import KIND_INDEX, KIND_SIZE, STD_SIZE, UNITS


@dataclass(frozen=True)
class SquadDef:
    lead: str                            # type porteur (units.py)
    name: str                            # nom affiché
    men: tuple[tuple[str, int], ...]     # (type, nombre), dans l'ordre des rangs
    fire: float                          # s de tir continu avec un chargement plein (sergent vivant, s'il y en a un)


SQUADS: tuple[SquadDef, ...] = (
    SquadDef("rifleman", "Fusiliers", (("sergeant", 1), ("rifleman", 2), ("hmg", 1), ("grenadier", 2), ("hmg", 1),
                                       ("rifleman", 2), ("sergeant", 1)), 45.0),        # deux équipes de cinq
    SquadDef("smg", "Assaut", (("smg", 4), ("sergeant", 1), ("smg", 3), ("grenadier", 2)), 30.0),
    SquadDef("hmg", "Appui", (("hmg", 2), ("rifleman", 1), ("sergeant", 1), ("rifleman", 2), ("hmg", 2)), 35.0),
    SquadDef("sniper", "Tireurs d'élite", (("sniper", 6),), 60.0),
    SquadDef("mortar", "Mortiers", (("rifleman", 2), ("sergeant", 1), ("rifleman", 1), ("mortar", 4)), 40.0),
    SquadDef("tank", "Chars", (("tank", 3),), 60.0),
)
SQUAD_OF: dict[int, SquadDef] = {KIND_INDEX[s.lead]: s for s in SQUADS}
SQUAD_MEN: dict[int, tuple[int, ...]] = {k: tuple(KIND_INDEX[i] for i, n in s.men for _ in range(n))
                                         for k, s in SQUAD_OF.items()}


def men_of(kind: int) -> tuple[int, ...]:
    """Types des soldats d'un régiment complet de ce type, dans l'ordre des places."""
    return SQUAD_MEN.get(kind) or (kind,) * int(KIND_SIZE[kind])


def info() -> dict:
    """Pour le client (message hello) : {type porteur: {nom, soldats [[type, nombre]…], s de tir continu}}."""
    return {k: {"name": s.name, "men": [[t, SQUAD_MEN[k].count(t)] for t in dict.fromkeys(SQUAD_MEN[k])],
                "fire": s.fire} for k, s in SQUAD_OF.items()}


def validate(squads: tuple[SquadDef, ...] = SQUADS) -> list[str]:
    errors = []
    for s in squads:
        ids = [i for i, n in s.men for _ in range(n)]
        if s.lead not in ids:
            errors.append(f"{s.lead} : le porteur doit faire partie de l'escouade")
        if len(ids) != UNITS[KIND_INDEX[s.lead]].size or not 1 <= len(ids) <= STD_SIZE:
            errors.append(f"{s.lead} : {len(ids)} soldats, effectif {UNITS[KIND_INDEX[s.lead]].size}")
        if s.fire <= 0:
            errors.append(f"{s.lead} : durée de tir invalide")
    return errors
