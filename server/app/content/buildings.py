"""Bâtiments des commandants (étape C1, 17/12/2026 ; plan : docs/PLAN.md § 5) : données PURES.

Un commandant bâtit dans un RAYON autour du QG (BUILD_R), ou près d'un de ses bâtiments terminés (BUILD_NEAR) ; jamais
sur un obstacle, un gisement, la place d'armes ni un autre bâtiment. Il faut un OUVRIER
(content/workers.py) : le chantier n'avance que si quelqu'un y travaille, plus vite à plusieurs, et prend l'or AU FIL
de la construction (`cost` au total) : sans or, il s'arrête, et reprend dès qu'il y en a. Ses PV montent avec
l'avancement (BUILD_HP_START au début) ; les monstres frappent les bâtiments à leur portée.

Types (le numéro = la position dans BUILDINGS : il circule dans les messages, ne jamais le changer) :
- CASERNE : d'un MODÈLE de sa faction (`hall`, content/halls.py) ; forme plusieurs types d'unités, débloqués en
  l'améliorant (T1, T2, T3), un régiment à la fois, un soldat après l'autre par sa porte. Elle a sa propre file ; en
  bâtir plusieurs = plusieurs régiments en même temps. Aucune au départ.
- TOUR (étape C2) : tire seule sur le monstre le plus proche à portée (volants compris), toutes les `period` s ;
  au plus `limit` par commandant. Les monstres qu'elle tue rapportent or et XP à son commandant (comme un sort).
- PALISSADE (étape C3) : se trace au glisser, en TRONÇONS de 2 x radius px (un bâtiment chacun). Terminée, elle arrête
  les monstres AU SOL (les volants passent), qui la longent ou la frappent ; la carte de flux la rend chère (la horde
  cherche une ouverture). Les soldats se faufilent entre les pieux.
- ATELIER (étape C4) : un seul par commandant ; terminé, il ouvre les RECHERCHES (content/research.py), une à la fois,
  payées au fil de l'avancement comme un chantier.
- BARRICADE (nains, 23/12/2026) : posée d'un coup par la compétence des ingénieurs (jamais par un ouvrier), même
  devant la horde ; même effet qu'une palissade, mais elle s'use et disparaît au bout de `life` s.
- MURAILLE et PORTE (24/12/2026, content/ramparts.py) : une palissade améliorée, une muraille percée (`base` = le type
  d'avant ; jamais bâties par un ouvrier ; `cost` = prix de l'amélioration d'un tronçon).
"""
from __future__ import annotations

from dataclasses import dataclass

BUILD_R = 900.0          # px : rayon de construction autour du centre du QG
BUILD_NEAR = 350.0       # px : ... ou autour d'un de ses bâtiments terminés (on étend la base de proche en proche)
BUILD_GAP = 10.0         # px : écart minimal entre deux bâtiments (bord à bord)
BUILD_HP_START = 0.1     # part des PV d'un chantier qui vient d'être posé (le reste vient avec l'avancement)
MAX_BUILDINGS = 1024     # places de bâtiments (tous commandants ; une palissade = un bâtiment par tronçon)
WALL_MAX_SEGS = 40       # tronçons au plus par tracé de palissade


@dataclass(frozen=True)
class BuildingDef:
    id: str              # identifiant stable (messages, client)
    name: str            # nom affiché
    cost: float          # or au total, prélevé au fil du chantier
    build_time: float    # s de chantier pour UN ouvrier (avec assez d'or)
    hp: float            # PV une fois terminé
    radius: float        # px : emprise (cercle) ; un monstre le frappe à radius + sa portée
    desc: str = ""
    hall: bool = False       # caserne : se bâtit selon un modèle de sa faction (content/halls.py)
    limit: int = 0           # au plus tant par commandant (0 = sans limite propre)
    reach: float = 0.0       # px : portée de tir depuis le centre (0 = ne tire pas)
    damage: float = 0.0      # dégâts d'un tir
    period: float = 0.0      # s entre deux tirs
    wall: bool = False       # palissade : arrête les monstres au sol, se pose en tronçons jointifs
    research: bool = False   # atelier : ouvre les recherches
    life: float = 0.0        # s avant de s'effondrer (0 = durable) ; posé par une compétence, pas par un ouvrier
    base: str = ""           # s'obtient en améliorant un bâtiment de ce type (muraille, porte)
    fem: bool = True         # nom féminin (« Votre tour est détruite. »)


BUILDINGS: tuple[BuildingDef, ...] = (
    BuildingDef("barracks", "Caserne", 150.0, 20.0, 1500.0, 56.0,
                "Forme un régiment à la fois. L'améliorer débloque de nouvelles troupes.", hall=True),
    # Premier jet (17/12) : ~55 dégâts/s, un peu plus loin que les archers (200) ; une compagnie d'archers fait ~210.
    BuildingDef("tower", "Tour", 300.0, 25.0, 1500.0, 24.0,
                "Tire seule sur le monstre le plus proche (volants compris), plus loin que les archers.",
                limit=6, reach=320.0, damage=66.0, period=1.2),
    # Premier jet (17/12) : 20 or et 4 s par tronçon de 32 px ; 600 PV (un orc ~44 dps la perce en ~14 s seul)
    BuildingDef("palisade", "Palissade", 20.0, 4.0, 600.0, 16.0,
                "Pieux jointifs tracés au glisser : arrêtent les monstres au sol, qui cherchent à les contourner.",
                limit=200, wall=True),
    # Premier jet (18/12) : plus solide qu'une caserne, c'est un investissement
    BuildingDef("workshop", "Atelier", 400.0, 40.0, 2000.0, 30.0,
                "Ouvre les recherches (forge, armures, maçonnerie…), une à la fois, payées au fil de l'avancement.",
                limit=1, research=True, fem=False),
    BuildingDef("barricade", "Barricade", 0.0, 1.0, 900.0, 16.0,
                "Posée par les ingénieurs nains : arrête les monstres au sol, puis s'effondre.", wall=True, life=45.0),
    # Premiers jets (24/12) : un orc (~44 dps, x 2,75 au réglage du jeu) perce un tronçon de muraille en ~20 à 55 s
    BuildingDef("wall", "Muraille", 40.0, 12.0, 2400.0, 16.0,
                "On y monte par l'intérieur : les tireurs portent plus loin et la mêlée du dehors ne les atteint pas.",
                limit=200, wall=True, base="palisade"),
    BuildingDef("gate", "Porte", 30.0, 8.0, 2000.0, 16.0,
                "S'ouvre pour laisser passer vos troupes, se ferme si personne n'est dans le passage.",
                limit=200, wall=True, base="wall"),
)
BUILDING_INDEX = {b.id: i for i, b in enumerate(BUILDINGS)}
BARRACKS = BUILDING_INDEX["barracks"]
TOWER = BUILDING_INDEX["tower"]
PALISADE = BUILDING_INDEX["palisade"]
WORKSHOP = BUILDING_INDEX["workshop"]
BARRICADE = BUILDING_INDEX["barricade"]
WALL = BUILDING_INDEX["wall"]
GATE = BUILDING_INDEX["gate"]
WALLS = tuple(i for i, b in enumerate(BUILDINGS) if b.wall)      # tous de même emprise (radius 16)


def info() -> list[dict]:
    """Catalogue envoyé au client (message hello)."""
    return [{"id": b.id, "name": b.name, "cost": b.cost, "time": b.build_time, "hp": b.hp, "r": b.radius,
             "desc": b.desc, "hall": b.hall, "limit": b.limit, "reach": b.reach,
             "dps": round(b.damage / b.period, 1) if b.period else 0, "wall": b.wall, "research": b.research,
             "life": b.life, "base": b.base}
            for b in BUILDINGS]


def validate() -> list[str]:
    errors = []
    if len(BUILDING_INDEX) != len(BUILDINGS):
        errors.append("identifiants en double")
    for b in BUILDINGS:
        if b.cost < 0 or b.build_time <= 0 or b.hp <= 0 or b.radius <= 0 or not b.name:
            errors.append(f"{b.id} : valeurs invalides")
        if b.reach and (b.damage <= 0 or b.period <= 0):
            errors.append(f"{b.id} : une portée de tir demande des dégâts et une cadence")
    return errors
