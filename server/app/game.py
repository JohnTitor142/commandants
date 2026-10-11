"""Commandants : logique de jeu (RTS vue de dessus, physique 2D pymunk).

Aucun I/O ici : le module est pur, donc testable sans réseau.

Règles (v1)
-----------
- Deux équipes (0 = Bleu, 1 = Rouge), jusqu'à 3 commandants chacune (humains ou IA). Chaque équipe a un QG.
  Détruire le QG ennemi = victoire ; nouvelle partie après un court écran de fin. Pas de limite de temps.
- Chaque commandant gagne de l'or en continu (INCOME par seconde, départ START_GOLD).
- Bâtiments (coût, PV, taille) posés seulement près de son camp (BUILD_RADIUS autour d'un bâtiment terminé de
  son équipe), jamais sur un obstacle ni collés à un autre bâtiment (BUILD_GAP : les unités passent toujours).
  Construction avec un court délai : le bâtiment apparaît tout de suite (attaquable) mais ne produit / ne tire
  qu'une fois terminé ; ses PV montent pendant le chantier.
- Caserne -> fantassins, Archerie -> archers, Écurie -> cavaliers, Tour -> tire seule. Le QG se défend un peu.
- File de production par bâtiment (payée à la commande) avec point de ralliement ; plafond d'unités.
- Combat : une unité au repos ou en attaque-mouvement prend pour cible l'ennemi le plus proche dans son rayon
  d'alerte ; dégâts par coup avec temps de recharge. Pas de tir ami.
- Le serveur fait autorité : les clients n'envoient que des intentions, vérifiées ici (propriété, coûts, place).

Notions de jeu
--------------
- tick : un pas de simulation (TICK_RATE par seconde). Tout avance par petits pas fixes.
- carte des distances (flow field) : voir nav.py. Un ordre de groupe = une seule carte partagée.
"""
from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass, field

import numpy as np
import pymunk
from pymunk import ShapeFilter

from .maps import MapDef, get_map
from .nav import FieldCache, NavGrid

TICK_RATE = 30
SNAPSHOT_EVERY = 2                 # un snapshot tous les 2 ticks (15 par seconde)
# À incrémenter à chaque changement du protocole : un client d'une autre version se recharge tout seul.
PROTOCOL_VERSION = 2
SUBSTEPS = 2                       # pas de physique par tick (60 Hz)
FULL_SYNC_EVERY = 5.0              # s entre deux resynchronisations complètes

# --- Équipes et économie -----------------------------------------------------
TEAMS = (0, 1)
TEAM_SIZE = 3                      # commandants max par équipe
START_GOLD = 200
INCOME = 6.0                       # or par seconde et par commandant au début...
INCOME_RAMP = 0.15                 # ... +15 % par minute de partie (les armées grossissent, la partie avance)
INCOME_MAX = 4.0                   # plafonné à 4 fois le revenu de départ
UNIT_CAP = 40                      # unités max par commandant (perfs : 6 x 40 = 240)
QUEUE_MAX = 5                      # commandes max dans la file d'un bâtiment
END_SECONDS = 10.0                 # écran de fin avant la partie suivante

# --- Construction ------------------------------------------------------------
BUILD_RADIUS = 520.0               # distance max (centre à centre) d'un bâtiment terminé de son équipe
BUILD_GAP = 64.0                   # espace libre minimal entre deux bâtiments (les unités y passent)
PLACE_CLEAR = 8.0                  # espace libre minimal entre un bâtiment et un obstacle (0 pour une palissade)
MAP_MARGIN = 40.0                  # pas de bâtiment collé au bord de la carte
CONSTRUCTION_HP = 0.1              # fraction des PV au début du chantier

# --- Déplacement et navigation -----------------------------------------------
GROUND_DAMPING = 0.02              # fraction de vitesse conservée après 1 s pour une unité qu'on pousse
NAV_CELL = 20.0
NAV_MARGIN = 15.0                  # une case est libre si la plus grosse unité y tient
FIELD_CACHE = 48                   # cartes des distances gardées en mémoire
FIELD_BUDGET = 1                   # cartes calculées au plus par tick (évite les pics)
REPLAN = (0.2, 0.35)               # s entre deux choix de cap (aléatoire : on étale les calculs)
LOOKAHEAD = 8                      # cases suivies le long de la pente pour couper les virages
DIRECT_RANGE = 500.0               # en deçà, si la voie est libre, on va tout droit (pas de carte)
ARRIVE = 8.0                       # distance d'arrivée à sa place dans le groupe
FORMATION_SPACING = 2.3            # écart entre places d'arrivée, en rayons d'unité
SCAN_PERIOD = (0.25, 0.4)          # s entre deux recherches de cible
LEASH = 450.0                      # une unité au repos ne poursuit pas plus loin que ça de sa position
CHASE_CELL = 3                     # cases regroupées pour partager la carte de poursuite d'une cible mobile


@dataclass(frozen=True)
class UnitKind:
    label: str
    cost: int
    train: float                   # s de production
    hp: int
    speed: float                   # px/s
    radius: float                  # <= NAV_MARGIN : la navigation suppose que toute unité tient dans une case libre
    damage: float
    cooldown: float                # s entre deux coups
    range: float                   # distance (entre les bords) pour frapper / tirer
    alert: float                   # rayon d'acquisition automatique d'une cible
    ranged: bool = False
    mass: float = 1.0
    tags: tuple = ()               # classes de l'unité : voir CLASSES
    bonus: tuple = ()              # ((classe de la cible, multiplicateur), ...) : les multiplicateurs se cumulent
    siege: float = 1.0             # multiplicateur de dégâts contre les bâtiments
    only_buildings: bool = False   # engins de siège : n'attaquent QUE les bâtiments (ignorent les unités)
    heal: float = 0.0              # soigneur : PV rendus par soin à un allié (n'attaque pas)
    shot: int = 0                  # projectile affiché par le client : 0 flèche, 1 carreau, 2 pierre, 3 soin
    desc: str = ""


# Classes d'unités (pierre-feuille-ciseaux, table complète dans README.md) :
#   inf = infanterie, arc = archers à pied, cav = cavalerie, lourd = armure lourde (les flèches font ×0,5),
#   siege = engin de siège, soin = soigneur.
CLASSES = ("inf", "arc", "cav", "lourd", "siege", "soin")
_ARROWS = (("inf", 1.3), ("lourd", 0.5))       # flèches : efficaces sur l'infanterie légère, pas sur l'armure

# Colonnes : libellé, coût, temps, PV, vitesse, rayon, dégâts, recharge, portée, alerte.
UNITS: dict[str, UnitKind] = {
    # --- Caserne
    "militia": UnitKind(
        "Milicien", 30, 4.0, 90, 88, 12, 6, 1.0, 6, 240, mass=2.5, tags=("inf",), bonus=(("siege", 2.0),),
        siege=1.5, desc="Épéiste rapide et bon marché, peu efficace. ×2 contre les engins de siège."),
    "spearman": UnitKind(
        "Lancier", 55, 6.0, 170, 74, 13, 11, 1.1, 22, 240, mass=3, tags=("inf",), bonus=(("cav", 3.0),),
        desc="Longue allonge, ×3 contre la cavalerie. Faible contre les archers et l'infanterie lourde."),
    "manatarms": UnitKind(
        "Homme d'armes", 120, 9.0, 340, 64, 14, 18, 1.1, 6, 240, mass=5, tags=("inf", "lourd"),
        bonus=(("inf", 1.5),), siege=1.5,
        desc="Infanterie lourde : ×1,5 contre l'infanterie, les flèches l'égratignent. Craint les arbalétriers."),
    # --- Archerie
    "archer": UnitKind(
        "Archer", 45, 5.0, 70, 80, 11, 9, 1.3, 150, 220, ranged=True, mass=1.5, tags=("arc",), bonus=_ARROWS,
        desc="Tireur de base, fragile, portée courte. ×1,3 contre l'infanterie légère."),
    "longbow": UnitKind(
        "Archer long", 85, 7.0, 80, 74, 11, 18, 2.4, 270, 300, ranged=True, mass=1.5, tags=("arc",),
        bonus=_ARROWS, desc="Tire de très loin, mais lentement. ×1,3 contre l'infanterie légère."),
    "crossbow": UnitKind(
        "Arbalétrier", 110, 8.0, 170, 58, 13, 30, 2.2, 170, 230, ranged=True, mass=2.5, tags=("arc",),
        bonus=(("lourd", 2.5),), shot=1,
        desc="Lent mais résistant, gros dégâts ; ses carreaux percent l'armure (×2,5 contre les unités lourdes)."),
    # --- Écurie
    "scout": UnitKind(
        "Éclaireur", 60, 5.0, 120, 170, 13, 8, 0.9, 6, 320, mass=3, tags=("cav",),
        bonus=(("arc", 2.0), ("siege", 2.0), ("soin", 2.0)),
        desc="Très rapide et fragile : chasse les archers, les engins de siège et les moines (×2)."),
    "cavalry": UnitKind(
        "Cavalier", 100, 8.0, 210, 135, 14, 16, 1.1, 6, 280, mass=4, tags=("cav",),
        bonus=(("arc", 1.75), ("siege", 2.0)), siege=1.2,
        desc="Cavalerie polyvalente : ×1,75 contre les archers. Craint les lanciers."),
    "knight": UnitKind(
        "Chevalier", 175, 11.0, 430, 118, 15, 28, 1.2, 6, 280, mass=6, tags=("cav", "lourd"),
        bonus=(("arc", 1.5),), siege=1.2,
        desc="Cavalerie lourde, chère et redoutable. Craint les lanciers et les arbalétriers."),
    "horse_archer": UnitKind(
        "Archer monté", 120, 9.0, 140, 140, 14, 11, 1.5, 160, 260, ranged=True, mass=3.5, tags=("cav",),
        bonus=_ARROWS, desc="Tireur rapide : harcèle l'infanterie légère. Compte comme cavalerie (lanciers ×3)."),
    # --- Atelier de siège
    "ram": UnitKind(
        "Bélier", 150, 12.0, 500, 48, 15, 60, 2.5, 6, 240, mass=12, tags=("siege", "lourd"), only_buildings=True,
        desc="N'attaque que les bâtiments, mais très fort. Résiste aux flèches ; à protéger de la mêlée."),
    "catapult": UnitKind(
        "Catapulte", 200, 14.0, 170, 42, 15, 75, 4.0, 330, 360, ranged=True, mass=6, tags=("siege",),
        only_buildings=True, shot=2,
        desc="N'attaque que les bâtiments, de plus loin que les tours. Très fragile au contact."),
    # --- Temple
    "monk": UnitKind(
        "Moine", 80, 8.0, 90, 72, 11, 0, 1.2, 110, 260, mass=1.5, tags=("soin",), heal=8,
        desc="Soigne les alliés blessés proches (8 PV toutes les 1,2 s). N'attaque pas."),
}


def damage_multiplier(attacker: UnitKind, target: UnitKind) -> float:
    """Multiplicateur de dégâts d'un type d'unité contre un autre (produit des bonus des classes de la cible)."""
    m = 1.0
    for tag, mult in attacker.bonus:
        if tag in target.tags:
            m *= mult
    return m


@dataclass(frozen=True)
class BuildingKind:
    label: str
    cost: int
    hp: int
    size: float                    # côté du carré
    build_time: float
    trains: tuple = ()             # types d'unités produites
    damage: float = 0.0            # > 0 : tire seul sur les unités ennemies à portée
    cooldown: float = 1.0
    range: float = 0.0
    buildable: bool = True
    wall: bool = False             # palissade : peut toucher une autre palissade et coller aux obstacles, n'étend
    #                                pas la zone de construction ; interdite si elle coupe les bases l'une de l'autre
    desc: str = ""


BUILDINGS: dict[str, BuildingKind] = {
    "hq": BuildingKind("Quartier général", 0, 4500, 150, 0, damage=14, cooldown=1.0, range=230, buildable=False,
                       desc="Se défend seul. Le perdre, c'est perdre la partie."),
    "barracks": BuildingKind("Caserne", 150, 700, 120, 8, trains=("militia", "spearman", "manatarms"),
                             desc="Infanterie : miliciens, lanciers, hommes d'armes."),
    "archery": BuildingKind("Archerie", 175, 600, 120, 8, trains=("archer", "longbow", "crossbow"),
                            desc="Tireurs : archers, archers longs, arbalétriers."),
    "stable": BuildingKind("Écurie", 225, 700, 130, 10, trains=("scout", "cavalry", "horse_archer", "knight"),
                           desc="Cavalerie : éclaireurs, cavaliers, archers montés, chevaliers."),
    "tower": BuildingKind("Tour", 125, 650, 64, 8, damage=14, cooldown=1.2, range=240,
                          desc="Tire seule sur les unités ennemies à portée."),
    "workshop": BuildingKind("Atelier de siège", 250, 750, 130, 12, trains=("ram", "catapult"),
                             desc="Engins de siège : béliers, catapultes (n'attaquent que les bâtiments)."),
    "temple": BuildingKind("Temple", 175, 550, 100, 10, trains=("monk",), desc="Forme les moines soigneurs."),
    "wall": BuildingKind("Palissade", 20, 600, 40, 4, wall=True,
                         desc="Bloque le passage (glisser pour tracer une ligne). Ne peut pas couper les deux camps."),
}

# --- IA ----------------------------------------------------------------------
AI_THINK = 1.0                     # s entre deux décisions d'un commandant IA
AI_NAMES = ("Alpha", "Bravo", "Charlie")
AI_BUILD_ORDERS = (                # un ordre de construction par place dans l'équipe
    ("barracks", "archery", "tower", "stable", "temple", "workshop"),
    ("archery", "barracks", "stable", "tower", "workshop", "archery"),
    ("stable", "barracks", "archery", "temple", "barracks", "tower"),
)
AI_EXTRA = ("barracks", "archery", "stable", "workshop")   # production en plus quand l'or s'accumule...
AI_RICH = 500                      # ... au-delà de cette somme...
AI_MAX_BUILDINGS = 8               # ... jusqu'à ce nombre de bâtiments par commandant IA (palissades non comptées)
# Choix de l'unité à former : poids de base, puis multiplié par l'efficacité contre l'armée ennemie (contres) et,
# quand l'or le permet, par le coût (montée en gamme). Part maximale de l'armée pour les engins et les moines.
AI_UNIT_WEIGHT = {"militia": 1.0, "spearman": 1.2, "manatarms": 1.0, "archer": 1.0, "longbow": 0.9, "crossbow": 0.9,
                  "scout": 0.6, "cavalry": 1.0, "knight": 1.0, "horse_archer": 0.7, "ram": 1.2, "catapult": 1.0,
                  "monk": 1.0}
AI_SHARE_MAX = {"siege": 0.15, "soin": 0.1}
AI_TIER_GOLD = 300                 # or à partir duquel l'IA favorise les unités chères
AI_WALL_GOLD = 60                  # or minimal pour poser une palissade (une par décision, avec au moins 10 unités)
AI_WALL_GATE = 70                  # demi-largeur (px) de la porte laissée au milieu du couloir...
AI_WALL_EACH = 3                   # ... et palissades de chaque côté de la porte
AI_WALL_AHEAD = 170                # distance de la ligne de palissades devant le point de rassemblement
AI_GRID = 40.0                     # pas de la grille d'emplacements testés par l'IA
AI_SPOT_TRIES = 40                 # emplacements vérifiés en entier au plus (les mieux placés)
AI_LANES = ("haut", "milieu", "bas")
WAVE_START, WAVE_GROWTH, WAVE_MAX = 16, 6, 60  # taille des vagues d'attaque de l'ÉQUIPE (unités)
AI_WAVE_PACE_MIN = 58.0            # une vague avance au pas de son unité la plus lente, mais pas en dessous de ça
AI_SIEGE_RADIUS = 650.0            # à moins de ça du QG ennemi, les unités de l'IA ne visent plus que lui
DEFEND_RADIUS = 700.0              # ennemis à moins de ça du QG : l'IA rappelle ses troupes...
DEFEND_MIN = 4                     # ... s'ils sont au moins aussi nombreux (sinon le QG et les tours suffisent)
RECALL_RADIUS = 1500.0             # seules les troupes à moins de ça du QG sont rappelées
SHOTS_MAX = 1200                   # traînées de tir gardées par snapshot (au-delà on les jette)
AI_WALL_SPOTS = 2                  # emplacements de palissade vérifiés au plus par décision (coût)

CAT_WALL, CAT_UNIT, CAT_BUILDING = 1, 2, 4


# ------------------------------------------------------------------ géométrie
def rect_circle_gap(x0: float, y0: float, x1: float, y1: float, cx: float, cy: float, r: float) -> float:
    """Distance entre un rectangle et le BORD d'un cercle (négative s'ils se chevauchent)."""
    dx = max(x0 - cx, 0.0, cx - x1)
    dy = max(y0 - cy, 0.0, cy - y1)
    return math.hypot(dx, dy) - r


def rect_poly_overlap(x0: float, y0: float, x1: float, y1: float, poly: tuple) -> bool:
    """Un rectangle et un polygone CONVEXE se chevauchent-ils ? (théorème des axes séparateurs)."""
    rect = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    axes = [(1.0, 0.0), (0.0, 1.0)]
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        axes.append((by - ay, ax - bx))
    for nx, ny in axes:
        p1 = [x * nx + y * ny for x, y in rect]
        p2 = [x * nx + y * ny for x, y in poly]
        if max(p1) <= min(p2) or max(p2) <= min(p1):
            return False
    return True


def formation_offsets(n: int, spacing: float) -> list[tuple[float, float]]:
    """n places autour du point d'arrivée, en nid d'abeille, les plus proches d'abord."""
    pts = []
    k = 0
    while len(pts) < n:
        k += 1
        pts = []
        for j in range(-k, k + 1):
            for i in range(-k, k + 1):
                x = (i + (0.5 if j % 2 else 0.0)) * spacing
                y = j * spacing * 0.866
                pts.append((x, y))
    pts.sort(key=lambda p: p[0] * p[0] + p[1] * p[1])
    return pts[:n]


# ------------------------------------------------------------------ entités
@dataclass
class Settings:
    map: str = "vallee"
    fill_to: int = 6               # complète avec des commandants IA jusqu'à N au total (0 = aucun)
    end_seconds: float = END_SECONDS


@dataclass(eq=False)
class AiBrain:
    think_at: float = 0.0
    wave: int = 0
    lane: str = "milieu"
    defend_at: float = -1e9        # dernier rappel des troupes
    build_retry: float = 0.0       # emplacement introuvable : pas de nouvel essai avant cet instant
    wall_spots: list = field(default_factory=list)   # emplacements de palissade encore à essayer (porte du couloir)
    walls_at: float = 0.0          # prochain recalcul de ces emplacements


@dataclass(eq=False)
class Commander:
    id: int
    name: str
    team: int
    slot: int                      # place dans l'équipe (0..TEAM_SIZE-1) : couleur, ordre de construction IA
    gold: float = START_GOLD
    ai: AiBrain | None = None

    @property
    def human(self) -> bool:
        return self.ai is None


@dataclass(eq=False)
class Unit:
    id: int
    kind: str
    owner: int
    team: int
    k: UnitKind
    body: pymunk.Body
    shape: pymunk.Circle
    hp: float
    mode: str = "idle"             # idle | move | amove (attaque-mouvement) | attack (ordre) | engage (auto)
    dest: tuple[float, float] | None = None       # sa place à l'arrivée
    offset: tuple[float, float] = (0.0, 0.0)      # sa place dans le groupe (relative au point visé)
    route: list = field(default_factory=list)     # étapes suivantes d'une attaque-mouvement (IA)
    fkey: tuple | None = None      # carte des distances suivie pour l'ordre en cours
    target: int | None = None
    home: tuple[float, float] | None = None       # engage depuis le repos : laisse
    resume: tuple | None = None    # attaque-mouvement à reprendre après un combat
    wp: tuple[float, float] | None = None         # cap courant
    replan_at: float = 0.0
    scan_at: float = 0.0
    cd: float = 0.0
    moving: bool = False
    vel: tuple[float, float] = (0.0, 0.0)
    pace: float = 0.0              # vitesse imposée en marche (vague de l'IA : on avance ensemble) ; 0 = libre
    prog_t: float = 0.0
    prog_pos: tuple[float, float] = (0.0, 0.0)
    sent: tuple[int, int] = (0, 0)
    sent_hp: int = 0

    @property
    def pos(self) -> tuple[float, float]:
        p = self.body.position
        return (p.x, p.y)


@dataclass(eq=False)
class Building:
    id: int
    kind: str
    owner: int | None              # None : QG, propriété de l'équipe
    team: int
    k: BuildingKind
    x: float
    y: float
    hp: float
    shape: pymunk.Poly
    built: float = 1.0             # avancement du chantier (1 = terminé)
    queue: list[str] = field(default_factory=list)
    progress: float = 0.0          # s écoulées sur l'unité en tête de file
    rally: tuple[float, float] | None = None
    cd: float = 0.0
    scan_at: float = 0.0
    target: int | None = None
    sent_hp: int = -1
    ai_next: str | None = None     # IA : prochaine unité voulue ici (on économise pour elle si besoin)...
    ai_since: float = 0.0          # ... depuis cet instant (la plus ancienne demande est servie en premier)

    @property
    def half(self) -> float:
        return self.k.size / 2

    @property
    def rect(self) -> tuple[float, float, float, float]:
        h = self.k.size / 2
        return (self.x - h, self.y - h, self.x + h, self.y + h)

    @property
    def done(self) -> bool:
        return self.built >= 1.0


class _Index:
    """Positions des unités et bâtiments d'une équipe, figées en tableaux numpy une fois par tick :
    chercher l'ennemi le plus proche devient un calcul vectoriel (rapide) plutôt qu'une boucle Python."""
    __slots__ = ("uid", "up", "ur", "uf", "bid", "bp", "bh")

    def __init__(self, units: list[Unit], buildings: list[Building]) -> None:
        self.uid = [u.id for u in units]
        self.up = np.array([u.pos for u in units], dtype=float).reshape(-1, 2)
        self.ur = np.array([u.k.radius for u in units], dtype=float)
        # fraction de PV des unités soignables (les engins de siège ne se soignent pas : 1 = rien à faire)
        self.uf = np.array([1.0 if "siege" in u.k.tags else u.hp / u.k.hp for u in units], dtype=float)
        self.bid = [b.id for b in buildings]
        self.bp = np.array([(b.x, b.y) for b in buildings], dtype=float).reshape(-1, 2)
        self.bh = np.array([b.half for b in buildings], dtype=float)


# -------------------------------------------------------------------- monde
class World:
    def __init__(self, settings: Settings | None = None, seed: int | None = 7) -> None:
        self.cfg = settings or Settings()
        self.rng = random.Random(seed)
        self.map: MapDef = get_map(self.cfg.map)
        self.space = pymunk.Space()
        self.space.damping = GROUND_DAMPING
        self._build_static()
        self.nav = NavGrid(self.map, NAV_CELL, NAV_MARGIN)
        self.fields = FieldCache(self.nav, FIELD_CACHE, FIELD_BUDGET)
        self.lanes = {0: self.map.lanes, 1: {k: list(reversed(v)) for k, v in self.map.lanes.items()}}
        self.commanders: dict[int, Commander] = {}
        self.units: dict[int, Unit] = {}
        self.buildings: dict[int, Building] = {}
        self._ids = itertools.count(1)          # unités ET bâtiments (une cible = un identifiant)
        self._cids = itertools.count(1)
        self._count: dict[int, int] = {}        # commandant -> unités en vie
        self._ix: dict[int, _Index] = {}
        self.tick = 0
        self.now = 0.0
        self.phase = "wait"                     # wait | play | end
        self.winner: int | None = None
        self.end_at = 0.0
        self.game_no = 0
        self.started_at = 0.0
        self.last_error = ""
        self._placed_ok: tuple | None = None
        self.team_wave: dict[int, int] = {}     # vagues lancées par les IA de chaque équipe
        # à envoyer au prochain snapshot
        self.events: list[list] = []
        self.shots: list[int] = []
        self._new_units: list[Unit] = []
        self._dead_units: list[int] = []
        self._dirty_buildings: set[int] = set()
        self._dead_buildings: list[int] = []
        self.roster_dirty = True
        self._full_at = -1e9
        self.new_game()

    # ------------------------------------------------------------ construction
    def _build_static(self) -> None:
        """Bords de carte, zones infranchissables (polygones convexes) et obstacles ronds : fixes."""
        sb = self.space.static_body
        w, h = self.map.w, self.map.h
        shapes: list[pymunk.Shape] = [pymunk.Segment(sb, a, b, 10) for a, b in (
            ((-10, -10), (w + 10, -10)), ((w + 10, -10), (w + 10, h + 10)),
            ((w + 10, h + 10), (-10, h + 10)), ((-10, h + 10), (-10, -10)))]
        shapes += [pymunk.Poly(sb, bl.poly) for bl in self.map.blockers]
        shapes += [pymunk.Circle(sb, ob.r, (ob.x, ob.y)) for ob in self.map.obstacles]
        for s in shapes:
            s.friction = 0.0
            s.filter = ShapeFilter(categories=CAT_WALL)
        self.space.add(*shapes)

    def new_game(self) -> None:
        """Remet la carte à zéro (unités, bâtiments, or) en gardant les commandants."""
        for u in self.units.values():
            self.space.remove(u.body, u.shape)
        for b in self.buildings.values():
            self.space.remove(b.shape)
        self.units.clear()
        self.buildings.clear()
        self._count.clear()
        self.nav.reset_dynamic()
        self.fields.clear()
        self.game_no += 1
        self.winner = None
        self.started_at = self.now
        self.team_wave = {t: 0 for t in TEAMS}
        self.events, self.shots = [], []
        self._new_units, self._dead_units, self._dead_buildings = [], [], []
        self._dirty_buildings = set()
        self._full_at = -1e9                     # resynchro complète au prochain snapshot
        for c in self.commanders.values():
            c.gold = START_GOLD
            if c.ai is not None:
                c.ai = self._new_brain(c)
        for team in TEAMS:
            x, y = self.map.hq[team]
            self._add_building(team, None, "hq", x, y, done=True)
        self._update_phase()

    def _new_brain(self, c: Commander) -> AiBrain:
        lane = AI_LANES[c.slot % len(AI_LANES)]
        return AiBrain(think_at=self.now + 0.3 * c.slot + 0.15 * c.team, lane=lane if lane in self.lanes[0]
                       else next(iter(self.lanes[0]), "milieu"))

    def _update_phase(self) -> None:
        if self.phase == "end":
            return
        teams = {c.team for c in self.commanders.values()}
        self.phase = "play" if teams == set(TEAMS) else "wait"

    # ------------------------------------------------------------ commandants
    @property
    def real_count(self) -> int:
        return sum(1 for c in self.commanders.values() if c.human)

    def can_join(self) -> bool:
        return self.real_count < len(TEAMS) * TEAM_SIZE

    def team_of(self, team: int) -> list[Commander]:
        return sorted((c for c in self.commanders.values() if c.team == team), key=lambda c: c.slot)

    def _team_target(self, team: int) -> int:
        """Nombre de commandants voulus dans l'équipe (IA comprises)."""
        return min(TEAM_SIZE, (self.cfg.fill_to + (1 if team == 0 else 0)) // 2)

    def _new_commander(self, team: int, name: str, ai: bool) -> Commander:
        used = {c.slot for c in self.team_of(team)}
        slot = next(s for s in range(TEAM_SIZE) if s not in used)
        c = Commander(next(self._cids), name, team, slot)
        if ai:
            c.name = f"{AI_NAMES[slot % len(AI_NAMES)]} (IA)"
            c.ai = self._new_brain(c)
        self.commanders[c.id] = c
        self._count[c.id] = 0
        self.roster_dirty = True
        return c

    def add_player(self, name: str) -> Commander | None:
        """Un humain arrive : il rejoint l'équipe qui a le moins d'humains, en prenant la place (et l'armée)
        d'un commandant IA s'il y en a un, sinon une place libre. None si tout est plein."""
        if not self.can_join():
            return None
        fresh = self.real_count == 0
        if fresh:                                # personne ne jouait : on repart d'une partie neuve
            self.commanders.clear()
            self._count.clear()
        clean = "".join(ch for ch in name if ch.isprintable()).strip()[:16]
        humans = {t: sum(1 for c in self.team_of(t) if c.human) for t in TEAMS}
        for team in sorted(TEAMS, key=lambda t: (humans[t], t)):
            if humans[team] >= TEAM_SIZE:
                continue
            ais = [c for c in self.team_of(team) if not c.human]
            if ais:
                c = ais[0]
                c.ai = None
                c.name = clean or f"Commandant {c.id}"
                self.roster_dirty = True
            else:
                c = self._new_commander(team, clean, ai=False)
                c.name = clean or f"Commandant {c.id}"
            break
        else:
            return None
        self.sync_ai()
        if fresh:
            self.new_game()
        else:
            self._update_phase()
        return c

    def remove_player(self, cid: int) -> None:
        c = self.commanders.get(cid)
        if c is None or not c.human:
            return
        if self.real_count == 1:                 # plus aucun humain : tout s'arrête (repart à neuf au suivant)
            self.commanders.clear()
            self.new_game()
            self.phase = "wait"
            self.roster_dirty = True
            return
        if len(self.team_of(c.team)) - 1 >= self._team_target(c.team):
            self._remove_commander(c)            # place pas nécessaire : il part avec son armée
        else:
            c.ai = self._new_brain(c)            # une IA reprend son armée
            c.name = f"{AI_NAMES[c.slot % len(AI_NAMES)]} (IA)"
        self.roster_dirty = True
        self._update_phase()

    def _remove_commander(self, c: Commander) -> None:
        for u in [u for u in self.units.values() if u.owner == c.id]:
            self._remove_unit(u)
        for b in [b for b in self.buildings.values() if b.owner == c.id]:
            self._remove_building(b)
        del self.commanders[c.id]
        self._count.pop(c.id, None)

    def sync_ai(self) -> None:
        """Complète chaque équipe avec des commandants IA jusqu'à la cible (fill_to / 2 par équipe)."""
        if self.real_count == 0:
            return
        for team in TEAMS:
            while len(self.team_of(team)) < self._team_target(team):
                self._new_commander(team, "", ai=True)

    def start_ai_match(self) -> None:
        """Partie 100 % IA (simulations et tests, sans réseau) : toutes les places voulues sont des IA."""
        for team in TEAMS:
            while len(self.team_of(team)) < self._team_target(team):
                self._new_commander(team, "", ai=True)
        self.new_game()

    def roster(self) -> list[list]:
        return [[c.id, c.name, c.team, c.slot, 0 if c.human else 1] for c in self.commanders.values()]

    # ------------------------------------------------------------ entités
    def entity(self, eid: int | None) -> Unit | Building | None:
        if eid is None:
            return None
        return self.units.get(eid) or self.buildings.get(eid)

    def hq(self, team: int) -> Building | None:
        return next((b for b in self.buildings.values() if b.kind == "hq" and b.team == team), None)

    def unit_count(self, cid: int) -> int:
        return self._count.get(cid, 0)

    def queued_count(self, cid: int) -> int:
        return sum(len(b.queue) for b in self.buildings.values() if b.owner == cid)

    def _add_unit(self, owner: Commander, kind: str, x: float, y: float) -> Unit:
        k = UNITS[kind]
        body = pymunk.Body(k.mass, float("inf"))
        body.position = (x, y)
        shape = pymunk.Circle(body, k.radius)
        shape.friction = 0.0
        shape.filter = ShapeFilter(categories=CAT_UNIT)
        self.space.add(body, shape)
        u = Unit(next(self._ids), kind, owner.id, owner.team, k, body, shape, float(k.hp),
                 scan_at=self.now, prog_t=self.now, prog_pos=(x, y), sent=(round(x), round(y)), sent_hp=k.hp)
        self.units[u.id] = u
        self._count[owner.id] = self._count.get(owner.id, 0) + 1
        self._new_units.append(u)
        return u

    def _remove_unit(self, u: Unit) -> None:
        if self.units.pop(u.id, None) is None:
            return
        self.space.remove(u.body, u.shape)
        self._count[u.owner] = max(0, self._count.get(u.owner, 1) - 1)
        if u in self._new_units:
            self._new_units.remove(u)            # né et mort entre deux snapshots : personne ne l'a vu
        else:
            self._dead_units.append(u.id)

    def _add_building(self, team: int, owner: int | None, kind: str, x: float, y: float,
                      done: bool = False) -> Building:
        k = BUILDINGS[kind]
        h = k.size / 2
        shape = pymunk.Poly(self.space.static_body, ((x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)))
        shape.friction = 0.0
        shape.filter = ShapeFilter(categories=CAT_BUILDING)
        self.space.add(shape)
        b = Building(next(self._ids), kind, owner, team, k, x, y, k.hp if done else k.hp * CONSTRUCTION_HP, shape,
                     built=1.0 if done else 0.0)
        self.buildings[b.id] = b
        self.nav.block_rect(*b.rect, add=True)
        self._dirty_buildings.add(b.id)
        return b

    def _remove_building(self, b: Building) -> None:
        if self.buildings.pop(b.id, None) is None:
            return
        self.space.remove(b.shape)
        self.nav.block_rect(*b.rect, add=False)
        self._dirty_buildings.discard(b.id)
        self._dead_buildings.append(b.id)

    # ------------------------------------------------------------ ordres (intentions des clients)
    def _own_units(self, cid: int, ids: list[int]) -> list[Unit]:
        out, seen = [], set()
        for i in ids:
            u = self.units.get(i)
            if u is not None and u.owner == cid and i not in seen:
                seen.add(i)
                out.append(u)
        return out

    def _clamp_point(self, x: float, y: float) -> tuple[float, float]:
        return (min(max(x, 1.0), self.map.w - 1.0), min(max(y, 1.0), self.map.h - 1.0))

    def order_move(self, cid: int, ids: list[int], x: float, y: float, attack: bool = False,
                   route: list[tuple[float, float]] | None = None, pace: float = 0.0) -> int:
        """Déplacement (ou attaque-mouvement) d'un groupe. Une seule carte des distances pour tout le groupe ;
        chaque unité reçoit sa place autour du point visé (dispersion) pour ne pas se battre pour le même pixel."""
        units = self._own_units(cid, ids)
        if not units or self.phase != "play":
            return 0
        x, y = self._clamp_point(x, y)
        nav = self.nav
        goal_c = nav.nearest_free(nav.cell_of(x, y), radius=12)
        gx, gy = nav.center(goal_c) if nav.is_blocked(nav.cell_of(x, y)) else (x, y)
        key = ("m", goal_c)
        spacing = FORMATION_SPACING * max(u.k.radius for u in units)
        offsets = formation_offsets(len(units), spacing)
        units.sort(key=lambda u: (u.pos[0] - gx) ** 2 + (u.pos[1] - gy) ** 2)
        for u, off in zip(units, offsets, strict=True):
            self._set_order(u, "amove" if attack else "move", gx, gy, off, key, list(route or []))
            u.pace = pace
        return len(units)

    def _set_order(self, u: Unit, mode: str, gx: float, gy: float, off: tuple[float, float], key: tuple,
                   route: list) -> None:
        dx, dy = gx + off[0], gy + off[1]
        dx, dy = self._clamp_point(dx, dy)
        if not self.nav.line_clear((gx, gy), (dx, dy)):
            dx, dy = gx, gy                      # sa place tombe derrière un obstacle : on vise le point même
        u.mode, u.dest, u.offset, u.fkey, u.route = mode, (dx, dy), off, key, route
        u.target, u.home, u.resume, u.wp, u.replan_at = None, None, None, None, 0.0
        u.prog_t, u.prog_pos = self.now, u.pos

    def order_attack(self, cid: int, ids: list[int], target: int) -> int:
        t = self.entity(target)
        units = self._own_units(cid, ids)
        if t is None or not units or self.phase != "play" or t.team == units[0].team:
            return 0                             # pas de tir ami
        units = [u for u in units if self._can_attack(u.k, t)]   # moines : jamais ; engins : bâtiments seulement
        for u in units:
            u.mode, u.target, u.home, u.resume, u.route, u.wp, u.replan_at = "attack", t.id, None, None, [], None, 0.0
        return len(units)

    @staticmethod
    def _can_attack(k: UnitKind, t: Unit | Building) -> bool:
        return k.damage > 0 and (not k.only_buildings or isinstance(t, Building))

    def order_stop(self, cid: int, ids: list[int]) -> int:
        units = self._own_units(cid, ids)
        for u in units:
            self._idle(u)
        return len(units)

    def _idle(self, u: Unit) -> None:
        u.mode, u.target, u.home, u.resume, u.route, u.dest, u.wp = "idle", None, None, None, [], None, None
        u.pace = 0.0

    def placement_error(self, team: int, kind: str, x: float, y: float) -> str | None:
        """None si un bâtiment de ce type peut être posé là par cette équipe, sinon la raison."""
        k = BUILDINGS.get(kind)
        if k is None or not k.buildable:
            return "type inconnu"
        h = k.size / 2
        x0, y0, x1, y1 = x - h, y - h, x + h, y + h
        if x0 < MAP_MARGIN or y0 < MAP_MARGIN or x1 > self.map.w - MAP_MARGIN or y1 > self.map.h - MAP_MARGIN:
            return "hors carte"
        if not any(b.team == team and b.done and not b.k.wall and math.hypot(b.x - x, b.y - y) <= BUILD_RADIUS
                   for b in self.buildings.values()):
            return "trop loin de votre camp"
        for b in self.buildings.values():
            g = 0.0 if (k.wall or b.k.wall) else BUILD_GAP      # une palissade peut toucher (pas chevaucher)
            bx0, by0, bx1, by1 = b.rect
            if x0 < bx1 + g and bx0 < x1 + g and y0 < by1 + g and by0 < y1 + g:
                return "trop près d'un bâtiment"
        c = 0.0 if k.wall else PLACE_CLEAR
        for bl in self.map.blockers:
            if rect_poly_overlap(x0 - c, y0 - c, x1 + c, y1 + c, bl.poly):
                return "obstacle"
        for ob in self.map.obstacles:
            if rect_circle_gap(x0, y0, x1, y1, ob.x, ob.y, ob.r) < c:
                return "obstacle"
        for u in self.units.values():
            if u.team != team or k.wall:         # palissade : aucune unité dessous (elle serait éjectée n'importe où)
                ux, uy = u.pos
                if rect_circle_gap(x0, y0, x1, y1, ux, uy, u.k.radius) < 0:
                    return "unités ennemies" if u.team != team else "unités sur place"
        if not self._stays_connected((x0, y0, x1, y1)):
            return "bloquerait le passage"
        self._placed_ok = (self.tick, team, kind, x, y)
        return None

    def _stays_connected(self, rect: tuple[float, float, float, float]) -> bool:
        """Après ce nouveau bâtiment, les deux QG restent-ils reliés à pied, et chaque bâtiment (hors palissades)
        reste-t-il atteignable ? (sinon des unités pourraient naître enfermées, ou la partie ne plus finir)"""
        nav = self.nav
        hq = [self.hq(t) for t in TEAMS]
        if None in hq or nav.ring_free(rect):
            return True
        return nav.stays_connected(rect, hq[0].rect, [b.rect for b in self.buildings.values() if not b.k.wall])

    def build(self, cid: int, kind: str, x: float, y: float) -> Building | None:
        c = self.commanders.get(cid)
        if c is None or self.phase != "play":
            self.last_error = "pas de partie"
            return None
        k = BUILDINGS.get(kind)
        if k is None or not k.buildable:
            self.last_error = "type inconnu"
            return None
        if c.gold < k.cost:
            self.last_error = "or insuffisant"
            return None
        # (déjà vérifié à l'instant, par exemple par l'IA qui cherchait une place : pas de second calcul de chemin)
        err = None if self._placed_ok == (self.tick, c.team, kind, x, y) else self.placement_error(c.team, kind, x, y)
        if err:
            self.last_error = err
            return None
        c.gold -= k.cost
        b = self._add_building(c.team, c.id, kind, x, y)
        self.events.append(["build", b.id])
        return b

    def train(self, cid: int, bid: int, kind: str) -> bool:
        c = self.commanders.get(cid)
        b = self.buildings.get(bid)
        if c is None or b is None or b.owner != cid or kind not in b.k.trains or self.phase != "play":
            return False
        k = UNITS[kind]
        if (c.gold < k.cost or len(b.queue) >= QUEUE_MAX
                or self.unit_count(cid) + self.queued_count(cid) >= UNIT_CAP):
            return False
        c.gold -= k.cost
        b.queue.append(kind)
        return True

    def set_rally(self, cid: int, bid: int, x: float, y: float) -> bool:
        b = self.buildings.get(bid)
        if b is None or b.owner != cid:
            return False
        b.rally = self._clamp_point(x, y)
        return True

    # ------------------------------------------------------------ boucle
    def step(self, dt: float = 1.0 / TICK_RATE) -> None:
        self.tick += 1
        self.now += dt
        if self.phase == "end":
            if self.now >= self.end_at:
                self.phase = "play"
                self.new_game()
            return
        if self.phase != "play":
            return
        self.fields.new_tick()
        income = self.income() * dt
        for c in self.commanders.values():
            c.gold += income
        self._index()
        for b in list(self.buildings.values()):
            if b.id in self.buildings:
                self._building_tick(b, dt)
            if self.phase != "play":
                return
        for c in list(self.commanders.values()):
            if c.ai is not None:
                self._ai_think(c)
        for u in list(self.units.values()):
            if u.id in self.units:
                self._unit_tick(u, dt)
            if self.phase != "play":
                return
        self._physics(dt)

    def income(self) -> float:
        """Or par seconde et par commandant : augmente avec la durée de la partie."""
        minutes = (self.now - self.started_at) / 60
        return INCOME * min(INCOME_MAX, 1 + INCOME_RAMP * minutes)

    def _physics(self, dt: float) -> None:
        movers = [u for u in self.units.values() if u.moving]
        h = dt / SUBSTEPS
        for _ in range(SUBSTEPS):
            for u in movers:
                u.body.velocity = u.vel
            self.space.step(h)

    def _index(self) -> None:
        # Les palissades ne sont pas dans l'index : personne ne les prend pour cible tout seul (ce sont des
        # obstacles qu'on contourne par la porte) ; on les attaque sur ordre explicite.
        for team in TEAMS:
            self._ix[team] = _Index([u for u in self.units.values() if u.team == team],
                                    [b for b in self.buildings.values() if b.team == team and not b.k.wall])

    def _nearest_enemy(self, team: int, x: float, y: float, radius: float,
                       units_only: bool = False, buildings_only: bool = False) -> Unit | Building | None:
        """Ennemi le plus proche (distance entre les bords) dans le rayon ; les unités passent avant les bâtiments."""
        ix = self._ix.get(1 - team)
        if ix is None:
            return None
        if ix.uid and not buildings_only:
            d = np.hypot(ix.up[:, 0] - x, ix.up[:, 1] - y) - ix.ur
            i = int(np.argmin(d))
            if d[i] <= radius:
                u = self.units.get(ix.uid[i])
                if u is not None:
                    return u
        if not units_only and ix.bid:
            dx = np.maximum(np.abs(ix.bp[:, 0] - x) - ix.bh, 0)
            dy = np.maximum(np.abs(ix.bp[:, 1] - y) - ix.bh, 0)
            d = np.hypot(dx, dy)
            i = int(np.argmin(d))
            if d[i] <= radius:
                return self.buildings.get(ix.bid[i])
        return None

    @staticmethod
    def _gap(x: float, y: float, r: float, t: Unit | Building) -> float:
        """Distance entre le bord d'un cercle (x, y, r) et le bord de la cible."""
        if isinstance(t, Unit):
            p = t.body.position
            return math.hypot(p.x - x, p.y - y) - r - t.k.radius
        x0, y0, x1, y1 = t.rect
        return rect_circle_gap(x0, y0, x1, y1, x, y, r)

    def _heal_target(self, u: Unit, x: float, y: float) -> Unit | None:
        """Allié blessé le plus mal en point dans le rayon d'alerte d'un soigneur (lui-même exclu)."""
        ix = self._ix.get(u.team)
        if ix is None or not ix.uid:
            return None
        d = np.hypot(ix.up[:, 0] - x, ix.up[:, 1] - y) - ix.ur
        score = np.where((d <= u.k.alert) & (ix.uf < 0.999), ix.uf + d / 1e5, np.inf)   # à égalité : le plus proche
        for i in np.argsort(score)[:3]:
            if not np.isfinite(score[i]):
                break
            t = self.units.get(ix.uid[i])
            if t is not None and t is not u and t.hp < t.k.hp:
                return t
        return None

    def _damage(self, t: Unit | Building, dmg: float, src: Unit | Building) -> None:
        t.hp -= dmg
        if isinstance(t, Unit):
            if t.hp <= 0:
                self._remove_unit(t)
            elif t.mode == "idle" and self._can_attack(t.k, src):   # attaqué au repos : on riposte (si on peut)
                t.mode, t.target, t.home = "engage", src.id, t.pos
        elif t.hp <= 0:
            self._destroy_building(t)

    def _destroy_building(self, b: Building) -> None:
        self.events.append(["boom", round(b.x), round(b.y), b.kind])
        self._remove_building(b)
        if b.kind == "hq":
            self.winner = 1 - b.team
            self.phase = "end"
            self.end_at = self.now + self.cfg.end_seconds
            self.events.append(["win", self.winner])

    def _shot(self, kind: int, x1: float, y1: float, x2: float, y2: float) -> None:
        """Trait à afficher : [type, x1, y1, x2, y2] (type : 0 flèche, 1 carreau, 2 pierre, 3 soin)."""
        if len(self.shots) < SHOTS_MAX * 5:
            self.shots += [kind, round(x1), round(y1), round(x2), round(y2)]

    # ------------------------------------------------------------ bâtiments
    def _building_tick(self, b: Building, dt: float) -> None:
        k = b.k
        if not b.done:
            b.built = min(1.0, b.built + dt / k.build_time)
            b.hp = min(float(k.hp), b.hp + k.hp * (1 - CONSTRUCTION_HP) * dt / k.build_time)
            if b.done:
                self._dirty_buildings.add(b.id)
            return
        if k.damage:
            self._building_attack(b, dt)
        if b.queue:
            b.progress += dt
            if b.progress >= UNITS[b.queue[0]].train and b.owner in self.commanders:
                if self.unit_count(b.owner) < UNIT_CAP:
                    self._spawn_from(b, b.queue.pop(0))
                    b.progress = 0.0
                else:
                    b.progress = UNITS[b.queue[0]].train   # plafond atteint : l'unité attend

    def _building_attack(self, b: Building, dt: float) -> None:
        b.cd = max(0.0, b.cd - dt)
        if b.cd > 0:
            return
        reach = b.half + b.k.range
        t = self.units.get(b.target) if b.target is not None else None
        if t is None or self._gap(b.x, b.y, 0, t) > reach:
            t = None
            if self.now >= b.scan_at:
                b.scan_at = self.now + 0.3
                e = self._nearest_enemy(b.team, b.x, b.y, reach, units_only=True)
                t = e if isinstance(e, Unit) else None
            b.target = t.id if t else None
        if t is not None:
            tx, ty = t.pos
            self._shot(0, b.x, b.y, tx, ty)
            self._damage(t, b.k.damage, b)
            b.cd = b.k.cooldown

    def _spawn_from(self, b: Building, kind: str) -> None:
        owner = self.commanders[b.owner]
        k = UNITS[kind]
        tx, ty = b.rally if b.rally else (self.map.w / 2, b.y)
        a = math.atan2(ty - b.y, tx - b.x)
        d = b.half * 1.42 + k.radius + 6         # juste à l'extérieur du carré, dans la direction du ralliement
        nav = self.nav
        c = nav.nearest_free(nav.cell_of(b.x + math.cos(a) * d, b.y + math.sin(a) * d), radius=6)
        x, y = nav.center(c)
        u = self._add_unit(owner, kind, x + self.rng.uniform(-3, 3), y + self.rng.uniform(-3, 3))
        if b.rally:
            self.order_move(owner.id, [u.id], *b.rally)

    # ------------------------------------------------------------ unités
    def _unit_tick(self, u: Unit, dt: float) -> None:
        u.cd = max(0.0, u.cd - dt)
        u.moving = False
        k = u.k
        x, y = u.pos
        t = self.entity(u.target)
        if k.heal and t is not None and t.hp >= t.k.hp:
            t = None                             # soigneur : allié guéri, on passe à un autre
        if u.target is not None and t is None:  # cible détruite (ou guérie)
            u.target = None
            if u.mode == "attack":
                self._idle(u)
            elif u.mode == "engage":
                self._resume(u)
        # recherche de cible : au repos, en attaque-mouvement, ou pour changer pendant un combat automatique
        if u.mode in ("idle", "amove", "engage") and self.now >= u.scan_at:
            u.scan_at = self.now + self.rng.uniform(*SCAN_PERIOD)
            if k.heal:                           # soigneur : l'allié le plus blessé, et on le garde jusqu'au bout
                e = self._heal_target(u, x, y) if t is None else None
            else:
                e = self._nearest_enemy(u.team, x, y, k.alert, buildings_only=k.only_buildings)
            if e is not None and e is not t:
                if t is None:
                    if u.mode == "amove":
                        u.resume = (u.dest, u.offset, u.fkey, u.route)
                        u.home = None
                    elif u.mode == "idle":
                        u.home = (x, y)
                    u.mode, u.target, t = "engage", e.id, e
                elif isinstance(e, Unit) and (isinstance(t, Building) or self._gap(x, y, k.radius, e)
                                              < self._gap(x, y, k.radius, t) - 40):
                    u.target, t = e.id, e        # une menace plus proche
        if t is not None:
            if u.mode == "engage" and u.home and math.hypot(x - u.home[0], y - u.home[1]) > LEASH:
                home = u.home
                self._idle(u)                    # trop loin : on revient à son poste
                u.mode, u.dest, u.fkey = "move", home, ("m", self.nav.cell_of(*home))
                return
            if self._gap(x, y, k.radius, t) <= k.range:
                self._strike(u, t, x, y)
                return
            if isinstance(t, Unit):
                tx, ty = t.pos
                c = self.nav.nearest_free(self.nav.cell_of(tx, ty))
                key = ("c", c[0] // CHASE_CELL, c[1] // CHASE_CELL)
                self._steer(u, (tx, ty), key, lambda c=c: [c], x, y)
            else:
                self._steer(u, (t.x, t.y), ("b", t.id), lambda t=t: self.nav.border_cells(*t.rect), x, y)
            return
        if u.mode in ("move", "amove") and u.dest is not None:
            dx, dy = u.dest
            d = math.hypot(dx - x, dy - y)
            if self.now - u.prog_t >= 1.0:      # bloqué près du but (groupe serré) : on considère qu'on y est
                stuck = math.hypot(x - u.prog_pos[0], y - u.prog_pos[1]) < 10
                u.prog_t, u.prog_pos = self.now, (x, y)
                if stuck and d < 160:
                    d = 0.0
            if d <= ARRIVE:
                if u.route:
                    nx, ny = u.route.pop(0)
                    c = self.nav.nearest_free(self.nav.cell_of(nx, ny), radius=12)
                    self._set_order(u, u.mode, *self.nav.center(c), u.offset, ("m", c), u.route)
                else:
                    self._idle(u)
                return
            key = u.fkey or ("m", self.nav.cell_of(dx, dy))
            self._steer(u, (dx, dy), key, lambda key=key: [key[1]], x, y)

    def _resume(self, u: Unit) -> None:
        if u.resume:
            dest, off, key, route = u.resume
            u.mode, u.dest, u.offset, u.fkey, u.route = "amove", dest, off, key, route
            u.target, u.resume, u.wp, u.replan_at = None, None, None, 0.0
            u.prog_t, u.prog_pos = self.now, u.pos
        else:
            self._idle(u)

    def _strike(self, u: Unit, t: Unit | Building, x: float, y: float) -> None:
        if u.cd > 0:
            return
        k = u.k
        u.cd = k.cooldown
        if k.heal:                               # soin d'un allié
            t.hp = min(float(t.k.hp), t.hp + k.heal)
            self._shot(3, x, y, *t.pos)
            return
        dmg = k.damage * (k.siege if isinstance(t, Building) else damage_multiplier(k, t.k))
        if k.ranged:
            tx, ty = t.pos if isinstance(t, Unit) else (t.x, t.y)
            self._shot(k.shot, x, y, tx, ty)
        self._damage(t, dmg, u)

    def _steer(self, u: Unit, goal: tuple[float, float], key: tuple, sources, x: float, y: float) -> None:
        wp = u.wp
        if wp is None or self.now >= u.replan_at or abs(wp[0] - x) + abs(wp[1] - y) < 6:
            u.replan_at = self.now + self.rng.uniform(*REPLAN)
            wp = u.wp = self._waypoint(goal, key, sources, x, y)
        vx, vy = wp[0] - x, wp[1] - y
        n = math.hypot(vx, vy)
        if n < 1e-6:
            return
        speed = u.k.speed if u.pace <= 0 or u.target is not None else min(u.k.speed, u.pace)   # au combat : libre
        s = speed / n
        u.vel = (vx * s, vy * s)
        u.moving = True

    def _waypoint(self, goal: tuple[float, float], key: tuple, sources, x: float, y: float) -> tuple[float, float]:
        """Prochain point à viser : tout droit si la voie est libre et proche, sinon le plus loin possible le long
        de la pente de la carte des distances (partagée par tout le groupe)."""
        nav = self.nav
        if abs(goal[0] - x) + abs(goal[1] - y) < DIRECT_RANGE and nav.line_clear((x, y), goal):
            return goal
        f = self.fields.get(key, sources)
        if f is None:
            return goal                          # carte pas encore calculée (budget du tick épuisé)
        c = nav.nearest_free(nav.cell_of(x, y))
        if not f.reachable(c):
            return goal
        k = c[0] * f.rows + c[1]
        path = []
        for _ in range(LOOKAHEAD):
            nk = f.nxt[k]
            if nk < 0:
                break
            k = int(nk)
            path.append(k)
        if not path:
            return goal
        for i in (len(path) - 1, len(path) // 2, len(path) // 4):
            pt = nav.center((path[i] // f.rows, path[i] % f.rows))
            if i == 0 or nav.line_clear((x, y), pt):
                return pt
        return nav.center((path[0] // f.rows, path[0] % f.rows))

    # ------------------------------------------------------------ IA
    def _gather_point(self, c: Commander) -> tuple[float, float]:
        lane = self.lanes[c.team].get(c.ai.lane if c.ai else "milieu")
        return lane[0] if lane else self.map.hq[c.team]

    def _ai_think(self, c: Commander) -> None:
        b = c.ai
        if self.now < b.think_at:
            return
        b.think_at = self.now + AI_THINK
        team = c.team
        hq = self.hq(team)
        enemy_hq = self.hq(1 - team)
        if hq is None or enemy_hq is None:
            return
        mine = [u for u in self.units.values() if u.owner == c.id]
        own_b = [x for x in self.buildings.values() if x.owner == c.id and not x.k.wall]
        gather = self._gather_point(c)

        # 1. défense : assez d'ennemis près du QG -> on rappelle les troupes proches qui ne se battent pas déjà
        threats = self._enemies_near(team, hq.x, hq.y, DEFEND_RADIUS)
        threat = threats[0] if len(threats) >= DEFEND_MIN else None
        if threat is not None and self.now - b.defend_at > 4.0:
            b.defend_at = self.now
            free = [u.id for u in mine if u.mode not in ("engage", "attack")
                    and math.hypot(u.pos[0] - hq.x, u.pos[1] - hq.y) < RECALL_RADIUS]
            self.order_move(c.id, free, *threat.pos, attack=True)

        # 2. construction : le premier bâtiment de l'ordre prévu qui manque (donc reconstruit ce qui a été détruit),
        #    puis des bâtiments de production en plus si l'or s'accumule. On économise si l'armée est déjà correcte.
        kind = self._ai_next_building(c, own_b)
        build_done = kind is None
        saving = False
        if kind is not None and self.now >= b.build_retry and self.fields.left > 0:
            producers = [x for x in own_b if x.k.trains]
            if c.gold >= BUILDINGS[kind].cost:
                self.fields.left = 0             # recherche coûteuse : pas de carte des distances ce tick-ci
                spot = self._ai_spot(c, kind, hq, gather)
                if spot is None or self.build(c.id, kind, *spot) is None:
                    b.build_retry = self.now + 10.0      # pas de place : on réessaiera plus tard
            elif not producers or len(mine) >= 5 * len(producers):
                saving = True

        # 3. production continue : un mélange d'unités, qui contre l'armée ennemie et monte en gamme avec l'or.
        #    Chaque bâtiment choisit sa prochaine unité ; la demande la plus ancienne est servie d'abord et, si on ne
        #    peut pas la payer, on économise pour elle (sinon les unités bon marché passeraient toujours devant).
        mix = None
        budget = c.gold
        producers = [x for x in own_b if x.k.trains and x.done]
        for x in producers:
            if x.rally != gather:
                x.rally = gather
            if x.ai_next is None and len(x.queue) < 2:
                if mix is None:
                    mix = self._army_mix(team, c.id)
                x.ai_next, x.ai_since = self._ai_pick_unit(c, x, mix), self.now
        for x in sorted(producers, key=lambda x: x.ai_since):
            if saving or x.ai_next is None or len(x.queue) >= 2:
                continue
            cost = UNITS[x.ai_next].cost
            if budget < cost:
                break                            # on économise pour la plus ancienne demande
            if self.train(c.id, x.id, x.ai_next):
                budget -= cost
            x.ai_next = None

        # 3 bis. palissades : une « porte » en travers de son couloir, quand l'or abonde et que le reste est bâti
        if not saving and build_done and c.gold >= AI_WALL_GOLD and len(mine) >= 10 and self.fields.left > 0:
            self._ai_wall(c, hq, gather)

        # 4. assaut : les unités arrivées près du QG ennemi l'attaquent lui seul (le détruire = la victoire)
        siege = [u.id for u in mine if u.mode in ("amove", "engage")
                 and math.hypot(u.pos[0] - enemy_hq.x, u.pos[1] - enemy_hq.y) < AI_SIEGE_RADIUS]
        if siege:
            self.order_attack(c.id, siege, enemy_hq.id)

        # 5. vagues d'attaque, coordonnées entre les IA de l'équipe : quand assez d'unités attendent à leurs points
        #    de rassemblement, TOUTES partent ensemble par le même couloir jusqu'au QG ennemi
        idle = [u for u in mine if u.mode == "idle"]
        if threat is None and c is next(x for x in self.team_of(team) if x.ai is not None):
            self._team_wave_check(team, enemy_hq)   # une fois par équipe (le premier commandant IA s'en charge)
        idle = [u for u in idle if u.mode == "idle"]
        far = [u for u in idle if math.hypot(u.pos[0] - gather[0], u.pos[1] - gather[1]) >= 400]
        near_enemy = [u.id for u in far if math.hypot(u.pos[0] - enemy_hq.x, u.pos[1] - enemy_hq.y) < 900]
        if near_enemy:
            self.order_move(c.id, near_enemy, enemy_hq.x, enemy_hq.y, attack=True)
        back = [u.id for u in far if u.id not in set(near_enemy)]
        if back:
            self.order_move(c.id, back, *gather)

    def _ai_next_building(self, c: Commander, own_b: list[Building]) -> str | None:
        have: dict[str, int] = {}
        for x in own_b:
            have[x.kind] = have.get(x.kind, 0) + 1
        need: dict[str, int] = {}
        for kind in AI_BUILD_ORDERS[c.slot % len(AI_BUILD_ORDERS)]:
            need[kind] = need.get(kind, 0) + 1
            if have.get(kind, 0) < need[kind]:
                return kind
        if len(own_b) < AI_MAX_BUILDINGS and c.gold >= AI_RICH:
            return AI_EXTRA[len(own_b) % len(AI_EXTRA)]
        return None

    def _army_mix(self, team: int, cid: int) -> dict:
        """Composition des armées : {"enemy": {type: nombre}, "mine": {classe: nombre}, "n": mes unités}."""
        enemy: dict[str, int] = {}
        mine: dict[str, int] = {}
        n = 0
        for u in self.units.values():
            if u.team != team:
                enemy[u.kind] = enemy.get(u.kind, 0) + 1
            elif u.owner == cid:
                n += 1
                for tag in u.k.tags:
                    mine[tag] = mine.get(tag, 0) + 1
        for b in self.buildings.values():            # unités en file : comptées comme déjà là
            if b.owner == cid:
                for kind in b.queue:
                    n += 1
                    for tag in UNITS[kind].tags:
                        mine[tag] = mine.get(tag, 0) + 1
        return {"enemy": enemy, "mine": mine, "n": n}

    def _ai_pick_unit(self, c: Commander, b: Building, mix: dict) -> str | None:
        """Prochaine unité à former dans ce bâtiment (l'IA économise ensuite pour la payer) : tirage pondéré.
        Poids = goût de base x efficacité contre l'armée ennemie (contres) x coût, d'autant plus favorisé que le
        revenu a grimpé (montée en gamme) ; engins de siège et moines plafonnés à une part de l'armée."""
        options, weights = [], []
        enemy = mix["enemy"]
        total = sum(enemy.values())
        # 0 en début de partie (unités bon marché) ... 1,5 quand le revenu a été multiplié par 2,5 (unités chères)
        tier = min(1.5, self.income() / INCOME - 1 + c.gold / AI_TIER_GOLD)
        for kind in b.k.trains:
            k = UNITS[kind]
            if any(mix["mine"].get(tag, 0) >= max(1.0, share * (mix["n"] + 1))
                   for tag, share in AI_SHARE_MAX.items() if tag in k.tags):
                continue
            w = AI_UNIT_WEIGHT.get(kind, 1.0)
            if total and k.damage and not k.only_buildings:   # les engins ne se battent pas contre les unités
                give = sum(n * damage_multiplier(k, UNITS[e]) for e, n in enemy.items()) / total
                take = sum(n * damage_multiplier(UNITS[e], k) for e, n in enemy.items()) / total
                w *= min(3.0, max(0.3, give / max(0.3, take)))
            w *= (k.cost / 60) ** (tier - 0.5)
            options.append(kind)
            weights.append(w)
        if not options:
            return None
        return self.rng.choices(options, weights)[0]

    def _ai_wall(self, c: Commander, hq: Building, gather: tuple[float, float]) -> None:
        """Pose au plus une palissade : de part et d'autre du couloir, devant le point de rassemblement, en
        laissant une porte au milieu. Les emplacements impossibles sont oubliés."""
        b = c.ai
        if not b.wall_spots:
            if self.now < b.walls_at:
                return
            b.walls_at = self.now + 45.0         # liste épuisée : on repasse plus tard (palissades détruites)
            lane = self.lanes[c.team].get(b.lane) or [gather, self.map.hq[1 - c.team]]
            nx, ny = lane[1] if len(lane) > 1 else self.map.hq[1 - c.team]
            dx, dy = nx - gather[0], ny - gather[1]
            n = math.hypot(dx, dy) or 1.0
            dx, dy = dx / n, dy / n
            cx, cy = gather[0] + dx * AI_WALL_AHEAD, gather[1] + dy * AI_WALL_AHEAD
            # palissades (carrés alignés sur les axes) en travers du couloir, jointives même en diagonale
            size = BUILDINGS["wall"].size
            step = size / max(abs(dx), abs(dy))
            b.wall_spots = [(round(cx - dy * s * o), round(cy + dx * s * o))
                            for i in range(AI_WALL_EACH) for s in (1, -1)
                            for o in (AI_WALL_GATE + size / 2 + i * step,)]
        tried = 0
        self.fields.left = 0                     # vérifications coûteuses : pas de carte des distances ce tick-ci
        while b.wall_spots and tried < AI_WALL_SPOTS:
            spot = b.wall_spots.pop(0)
            tried += 1
            if self.build(c.id, "wall", *spot) is not None:
                return

    def _enemies_near(self, team: int, x: float, y: float, radius: float) -> list[Unit]:
        """Unités ennemies dans le rayon, la plus proche d'abord."""
        ix = self._ix.get(1 - team)
        if ix is None or not ix.uid:
            return []
        d = np.hypot(ix.up[:, 0] - x, ix.up[:, 1] - y)
        out = [self.units.get(ix.uid[i]) for i in np.argsort(d) if d[i] <= radius]
        return [u for u in out if u is not None]

    def _team_wave_check(self, team: int, enemy_hq: Building) -> None:
        ais = [c for c in self.team_of(team) if c.ai is not None]
        gathers = {c.id: self._gather_point(c) for c in ais}
        ready: dict[int, list[int]] = {c.id: [] for c in ais}
        for u in self.units.values():
            g = gathers.get(u.owner)
            if g is not None and u.mode == "idle":
                x, y = u.pos
                if (x - g[0]) ** 2 + (y - g[1]) ** 2 < 400 * 400:
                    ready[u.owner].append(u.id)
        n = self.team_wave.get(team, 0)
        if sum(map(len, ready.values())) < min(WAVE_MAX, WAVE_START + WAVE_GROWTH * n):
            return
        lanes = sorted(self.lanes[team])
        lane = self.lanes[team].get(self.rng.choice(lanes), []) if lanes else []
        route = [*lane[1:], (enemy_hq.x, enemy_hq.y)]
        # toute la vague marche au pas des plus lents (sinon elle arrive en file et se fait battre morceau par morceau)
        pace = max(AI_WAVE_PACE_MIN, min((self.units[i].k.speed for ids in ready.values() for i in ids), default=0))
        for c in ais:
            if ready[c.id]:
                self.order_move(c.id, ready[c.id], *route[0], attack=True, route=route[1:], pace=pace)
            c.ai.wave += 1
        self.team_wave[team] = n + 1

    def _ai_spot(self, c: Commander, kind: str, hq: Building, gather: tuple[float, float]
                 ) -> tuple[float, float] | None:
        """Emplacement pour un bâtiment de l'IA : tours vers son couloir, production derrière le QG. On teste une
        grille autour du camp ; le tri grossier (bords, autres bâtiments, rayon de construction) est vectoriel,
        seules les meilleures places restantes passent la vérification complète."""
        fwd = 1 if hq.x < self.map.w / 2 else -1
        if kind == "tower":
            aim = (gather[0] * 0.7 + hq.x * 0.3, gather[1] * 0.7 + hq.y * 0.3)
        else:
            aim = (hq.x - fwd * 150, hq.y + (gather[1] - hq.y) * 0.6)
        h = BUILDINGS[kind].size / 2
        r = BUILD_RADIUS + 300
        gx, gy = np.meshgrid(np.arange(hq.x - r, hq.x + r, AI_GRID), np.arange(hq.y - r, hq.y + r, AI_GRID))
        x, y = gx.ravel(), gy.ravel()
        m = MAP_MARGIN + h
        ok = (x >= m) & (y >= m) & (x <= self.map.w - m) & (y <= self.map.h - m)
        near = np.zeros_like(ok)
        for bd in self.buildings.values():
            bx0, by0, bx1, by1 = bd.rect
            ok &= ~((x - h < bx1 + BUILD_GAP) & (bx0 < x + h + BUILD_GAP)
                    & (y - h < by1 + BUILD_GAP) & (by0 < y + h + BUILD_GAP))
            if bd.team == c.team and bd.done:
                near |= np.hypot(x - bd.x, y - bd.y) <= BUILD_RADIUS
        ok &= near
        if not ok.any():
            return None
        x, y = x[ok], y[ok]
        score = np.hypot(x - aim[0], y - aim[1]) + np.array([self.rng.uniform(0, 40) for _ in range(len(x))])
        for i in np.argsort(score)[:AI_SPOT_TRIES]:
            if self.placement_error(c.team, kind, float(x[i]), float(y[i])) is None:
                return (round(float(x[i])), round(float(y[i])))
        return None

    # --------------------------------------------------------------- snapshots
    @staticmethod
    def _unit_row(u: Unit, sent: bool = False) -> list:
        """sent=True : position et PV tels que diffusés au dernier snapshot (référence des écarts suivants)."""
        if sent:
            return [u.id, u.kind, u.owner, u.sent[0], u.sent[1], u.sent_hp]
        x, y = u.pos
        return [u.id, u.kind, u.owner, round(x), round(y), math.ceil(u.hp)]

    @staticmethod
    def _building_row(b: Building) -> list:
        return [b.id, b.kind, b.owner, b.team, round(b.x), round(b.y), math.ceil(b.hp), round(b.built * 100)]

    def full_state(self, sent: bool = False) -> dict:
        new = {u.id for u in self._new_units}
        return {"u": [self._unit_row(u, sent) for u in self.units.values() if not (sent and u.id in new)],
                "b": [self._building_row(b) for b in self.buildings.values()]}

    def static_info(self, cid: int) -> dict:
        m = self.map
        c = self.commanders.get(cid)
        return {
            "t": "welcome", "v": PROTOCOL_VERSION, "id": cid, "team": c.team if c else 0,
            "map": {
                "name": m.name, "w": m.w, "h": m.h, "base": m.base,
                "areas": [[a.ground, [[round(x), round(y)] for x, y in a.poly]] for a in m.areas],
                "blockers": [[b.kind, [[round(x), round(y)] for x, y in b.poly]] for b in m.blockers],
                "obstacles": [[o.kind, round(o.x), round(o.y), round(o.r)] for o in m.obstacles],
            },
            "units": {k: {"label": u.label, "cost": u.cost, "train": u.train, "hp": u.hp, "r": u.radius,
                          "range": u.range, "speed": u.speed, "dmg": u.damage, "cd": u.cooldown, "heal": u.heal,
                          "tags": list(u.tags), "bonus": [list(x) for x in u.bonus], "siege": u.siege,
                          "ranged": u.ranged, "onlyB": u.only_buildings, "desc": u.desc} for k, u in UNITS.items()},
            "buildings": {k: {"label": b.label, "cost": b.cost, "hp": b.hp, "size": b.size, "time": b.build_time,
                              "trains": list(b.trains), "range": b.range, "dmg": b.damage, "cd": b.cooldown,
                              "buildable": b.buildable, "wall": b.wall, "desc": b.desc}
                          for k, b in BUILDINGS.items()},
            "cfg": {"cap": UNIT_CAP, "income": INCOME, "radius": BUILD_RADIUS, "gap": BUILD_GAP,
                    "clear": PLACE_CLEAR, "margin": MAP_MARGIN, "queue": QUEUE_MAX, "team_size": TEAM_SIZE},
            # positions « déjà diffusées » : les écarts des snapshots suivants s'appliquent dessus
            "cmd": self.roster(), "g": self.game_no, "ph": self.phase, "full": self.full_state(sent=True),
        }

    def me(self, cid: int) -> dict:
        """Infos propres à un commandant : or, unités / plafond, files de production et ralliements."""
        c = self.commanders.get(cid)
        if c is None:
            return {"gold": 0, "inc": 0, "n": 0, "cap": UNIT_CAP, "q": []}
        q = []
        for b in self.buildings.values():
            if b.owner == cid and (b.queue or b.rally):
                pct = round(100 * b.progress / UNITS[b.queue[0]].train) if b.queue else 0
                q.append([b.id, pct, b.queue, *(map(round, b.rally) if b.rally else (None, None))])
        return {"gold": int(c.gold), "inc": round(self.income(), 1), "n": self.unit_count(cid), "cap": UNIT_CAP,
                "q": q}

    def _unit_deltas(self, snap: dict) -> None:
        new_ids = {u.id for u in self._new_units}
        # Unités qui ont bougé, codées en écarts pour économiser la bande passante : [écart d'identifiant avec la
        # précédente de la liste, dx, dy depuis la dernière position envoyée, ...]. Les identifiants sont croissants
        # dans le dictionnaire (ordre de création). La resynchro complète périodique rattrape toute dérive.
        moved: list[int] = []
        hp: list[int] = []
        prev = 0
        for u in self.units.values():
            if u.id in new_ids:
                continue
            p = u.body.position
            pos = (round(p.x), round(p.y))
            if pos != u.sent:
                moved += [u.id - prev, pos[0] - u.sent[0], pos[1] - u.sent[1]]
                prev = u.id
                u.sent = pos
            h = math.ceil(u.hp)
            if h != u.sent_hp:
                u.sent_hp = h
                hp += [u.id, h]
        if moved:
            snap["u"] = moved
        if hp:
            snap["uh"] = hp
        if self._new_units:
            snap["nu"] = [self._unit_row(u) for u in self._new_units]
            for u in self._new_units:
                u.sent, u.sent_hp = (round(u.pos[0]), round(u.pos[1])), math.ceil(u.hp)

    def snapshot(self) -> dict:
        """État commun à tous les clients depuis le snapshot précédent (seulement ce qui a changé)."""
        snap: dict = {"t": "s", "k": self.tick, "ph": self.phase, "g": self.game_no}
        if self.phase == "end":
            snap["wn"] = self.winner
            snap["et"] = round(max(0.0, self.end_at - self.now), 1)
        if self.now - self._full_at >= FULL_SYNC_EVERY:
            # Resynchro complète : positions absolues de tout le monde, qui deviennent la référence des écarts.
            self._full_at = self.now
            snap["full"] = self.full_state()
            for u in self.units.values():
                u.sent, u.sent_hp = (round(u.pos[0]), round(u.pos[1])), math.ceil(u.hp)
        else:
            self._unit_deltas(snap)
        if self._dead_units:
            snap["du"] = self._dead_units
        rows, bhp = [], []
        for b in self.buildings.values():
            h = math.ceil(b.hp)
            if b.id in self._dirty_buildings or not b.done:
                rows.append(self._building_row(b))
            elif h != b.sent_hp:
                bhp += [b.id, h]
            b.sent_hp = h
        if rows:
            snap["b"] = rows
        if bhp:
            snap["bh"] = bhp
        if self._dead_buildings:
            snap["db"] = self._dead_buildings
        if self.shots:
            snap["sh"] = self.shots
        if self.events:
            snap["ev"] = self.events
        if self.roster_dirty:
            snap["cmd"] = self.roster()
            self.roster_dirty = False
        self.events, self.shots = [], []
        self._new_units, self._dead_units, self._dead_buildings = [], [], []
        self._dirty_buildings = set()
        return snap
