"""Bâtiments des commandants (étape C1, 17/12/2026 ; plan : docs/PLAN.md § 5) : données PURES.

Un commandant bâtit dans un RAYON autour du QG (BUILD_R), ou près d'un de ses bâtiments terminés (BUILD_NEAR) ; jamais
sur un obstacle, un chemin de la horde, un gisement, la place d'armes ni un autre bâtiment. Le chantier prend l'or AU
FIL de la construction (cost / build_time par seconde) : sans or, il s'arrête, et reprend dès qu'il y en a. Ses PV
montent avec l'avancement (BUILD_HP_START au début) ; les monstres frappent les bâtiments à leur portée (comme les
mines).

Types (le numéro = la position dans BUILDINGS : il circule dans les messages, ne jamais le changer) :
- CASERNE : permet de recruter UN type d'unité de sa faction (`kind`), une seule par type et par commandant ; les
  recrues sortent de sa porte. Chaque commandant commence avec une caserne terminée par type de son armée de départ.
(Tours, palissades et atelier : étapes C2 à C4.)
"""
from __future__ import annotations

from dataclasses import dataclass

BUILD_R = 900.0          # px : rayon de construction autour du centre du QG
BUILD_NEAR = 350.0       # px : ... ou autour d'un de ses bâtiments terminés (on étend la base de proche en proche)
BUILD_GAP = 10.0         # px : écart minimal entre deux bâtiments (bord à bord)
BUILD_HP_START = 0.1     # part des PV d'un chantier qui vient d'être posé (le reste vient avec l'avancement)
MAX_BUILDINGS = 96       # places de bâtiments (tous commandants)


@dataclass(frozen=True)
class BuildingDef:
    id: str              # identifiant stable (messages, client)
    name: str            # nom affiché
    cost: float          # or au total, prélevé au fil du chantier
    build_time: float    # s de chantier (avec assez d'or)
    hp: float            # PV une fois terminé
    radius: float        # px : emprise (cercle) ; un monstre le frappe à radius + sa portée
    desc: str = ""
    per_kind: bool = False   # caserne : se bâtit pour un type d'unité de sa faction


BUILDINGS: tuple[BuildingDef, ...] = (
    BuildingDef("barracks", "Caserne", 150.0, 20.0, 1500.0, 30.0,
                "Permet de recruter un type d'unité ; les recrues sortent de sa porte.", per_kind=True),
)
BUILDING_INDEX = {b.id: i for i, b in enumerate(BUILDINGS)}
BARRACKS = BUILDING_INDEX["barracks"]


def info() -> list[dict]:
    """Catalogue envoyé au client (message hello)."""
    return [{"id": b.id, "name": b.name, "cost": b.cost, "time": b.build_time, "hp": b.hp, "r": b.radius,
             "desc": b.desc, "per_kind": b.per_kind} for b in BUILDINGS]


def validate() -> list[str]:
    errors = []
    if len(BUILDING_INDEX) != len(BUILDINGS):
        errors.append("identifiants en double")
    for b in BUILDINGS:
        if b.cost < 0 or b.build_time <= 0 or b.hp <= 0 or b.radius <= 0 or not b.name:
            errors.append(f"{b.id} : valeurs invalides")
    return errors
