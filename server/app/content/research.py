"""Recherches de l'ATELIER (étape C4, 18/12/2026 ; plan : docs/PLAN.md § 5) : données PURES.

Un commandant qui a un atelier TERMINÉ lance UNE recherche à la fois ; elle prend l'or AU FIL de l'avancement
(cost / time par seconde, comme un chantier) : sans or elle s'arrête, sans atelier (détruit) elle attend, et reprend
où elle en était. Une recherche finie est acquise pour la partie (même si l'atelier tombe ensuite).

Effets = multiplicateurs par commandant, lus par sim.py (`World.res_*`) :
- "atk"   : dégâts infligés par ses soldats du groupe (x mult) ;
- "taken" : dégâts reçus par ses soldats du groupe (x mult : 0,9 = 10 % de moins) ;
- "bld"   : dégâts reçus par ses bâtiments (x mult) ;
- "tower" : dégâts de ses tours (x mult) ;
- "mine"  : or de chaque charge de ses ouvriers (x mult).
Groupes (rôle des unités, content/units.py) : "all" (tous les soldats), "melee" (mêlée et tanks), "ranged" (tireurs
SANS dégâts de zone : archers, arquebusiers...), "zone" (tireurs à dégâts de zone : mages, chamans, grenadiers...).
Deux recherches du même effet se multiplient.

Le numéro d'une recherche = sa position dans RESEARCH : il circule dans les messages, ne jamais le changer (ajouter à
la FIN). Valeurs = premiers jets, à régler en jouant.
"""
from __future__ import annotations

from dataclasses import dataclass

STATS = ("atk", "taken", "bld", "tower", "mine")
GROUPS = ("all", "melee", "ranged", "zone")


@dataclass(frozen=True)
class ResearchDef:
    id: str              # identifiant stable
    name: str            # nom affiché
    cost: float          # or au total, prélevé au fil de la recherche
    time: float          # s de recherche (avec assez d'or)
    stat: str            # effet (STATS)
    mult: float          # multiplicateur
    group: str = "all"   # soldats concernés (atk / taken)
    requires: str = ""   # recherche à finir avant
    desc: str = ""


RESEARCH: tuple[ResearchDef, ...] = (
    ResearchDef("forge", "Forge", 300.0, 40.0, "atk", 1.10, "melee",
                desc="+10 % de dégâts pour la mêlée et les tanks."),
    ResearchDef("steel", "Acier trempé", 600.0, 60.0, "atk", 1.10, "melee", requires="forge",
                desc="Encore +10 % de dégâts pour la mêlée et les tanks."),
    ResearchDef("fletching", "Empennage", 300.0, 40.0, "atk", 1.10, "ranged",
                desc="+10 % de dégâts pour les tireurs (sauf ceux à dégâts de zone)."),
    ResearchDef("composite", "Arcs composites", 600.0, 60.0, "atk", 1.10, "ranged", requires="fletching",
                desc="Encore +10 % de dégâts pour les tireurs (sauf ceux à dégâts de zone)."),
    ResearchDef("grimoires", "Grimoires", 400.0, 45.0, "atk", 1.15, "zone",
                desc="+15 % de dégâts pour les tireurs de zone (mages, chamans, grenadiers…)."),
    ResearchDef("mail", "Cottes de mailles", 400.0, 50.0, "taken", 0.90,
                desc="Tous vos soldats reçoivent 10 % de dégâts en moins."),
    ResearchDef("plate", "Armures de plates", 800.0, 70.0, "taken", 0.90, requires="mail",
                desc="Encore 10 % de dégâts reçus en moins pour tous vos soldats."),
    ResearchDef("masonry", "Maçonnerie", 300.0, 40.0, "bld", 2.0 / 3.0,
                desc="Vos bâtiments (casernes, tours, palissades) reçoivent un tiers de dégâts en moins."),
    ResearchDef("ballistics", "Balistique", 400.0, 45.0, "tower", 1.25,
                desc="+25 % de dégâts pour vos tours."),
    ResearchDef("prospecting", "Prospection", 400.0, 50.0, "mine", 1.20,
                desc="+20 % d'or par charge rapportée par vos ouvriers."),
)
RESEARCH_INDEX = {r.id: i for i, r in enumerate(RESEARCH)}
REQUIRES = tuple(RESEARCH_INDEX[r.requires] if r.requires else -1 for r in RESEARCH)
# Ordre des recherches d'une IA riche (défense d'abord)
AI_RESEARCH = ("mail", "forge", "fletching", "masonry", "prospecting", "plate", "steel", "composite", "grimoires",
               "ballistics")


def info() -> list[dict]:
    """Catalogue envoyé au client (message hello)."""
    return [{"id": r.id, "name": r.name, "cost": r.cost, "time": r.time, "stat": r.stat, "mult": r.mult,
             "group": r.group, "requires": REQUIRES[i], "desc": r.desc} for i, r in enumerate(RESEARCH)]


def validate() -> list[str]:
    errors = []
    if len(RESEARCH_INDEX) != len(RESEARCH):
        errors.append("identifiants en double")
    for i, r in enumerate(RESEARCH):
        if r.cost < 0 or r.time <= 0 or r.mult <= 0 or not r.name:
            errors.append(f"{r.id} : valeurs invalides")
        if r.stat not in STATS:
            errors.append(f"{r.id} : effet inconnu {r.stat!r}")
        if r.group not in GROUPS:
            errors.append(f"{r.id} : groupe inconnu {r.group!r}")
        if r.requires and (r.requires not in RESEARCH_INDEX or RESEARCH_INDEX[r.requires] >= i):
            errors.append(f"{r.id} : prérequis {r.requires!r} inconnu ou déclaré après")
    if sorted(AI_RESEARCH) != sorted(r.id for r in RESEARCH):
        errors.append("AI_RESEARCH doit lister chaque recherche une fois")
    return errors
