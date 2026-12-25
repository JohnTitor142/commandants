"""Prototype de mesure (étape 0) : beaucoup d'unités simulées d'un coup avec numpy.

Idée clé : au lieu d'une boucle Python « pour chaque soldat » (trop lente à 3 000 unités), chaque propriété est un
TABLEAU (x, y, pv…) et chaque règle s'applique à tout le tableau en une opération (on dit « vectorisé »).

- Les monstres suivent une CARTE DE FLUX : une seule carte des distances vers le QG (Dijkstra, tcod), chaque case
  indique la direction à prendre ; toute la horde « descend la pente », comme un fluide.
- Les soldats appartiennent à des RÉGIMENTS en ligne : chacun rejoint sa place (« slot ») dans la formation.
- Moral : chaque mort le fait baisser ; à 0 le régiment se DÉBANDE vers le QG (désordonné, incontrôlable), puis se
  REFORME au QG (survivants d'abord, puis renforts des casernes) et revient à son poste.
- Aucune I/O ici : module pur, testable (tests/test_sim.py), mesurable (tools/bench.py).
"""
from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass, replace
from functools import lru_cache, partial

import numpy as np
import tcod.path

from .content import aihelp as aih
from .content import augments as ag
from .content import buildings as bld
from .content import champions as chp
from .content import dark as dk
from .content import dragon as dr
from .content import endless as el
from .content import forge as fg
from .content import lich as li
from .content import mobs as mb
from .content import nests as nst
from .content import raiders as rd
from .content import ramparts as rmp
from .content import relics as rl
from .content import sandworm as sw
from .content import scores as sc
from .content import veterans as vet
from .content import workers as wk
from .content.bestiary import bestiary
from .content.bossattacks import BODIES as BOSS_BODIES
from .content.bossattacks import DASH_SPEED as BOSS_DASH_SPEED
from .content.bossattacks import FIRST_DELAY as BOSS_FIRST_DELAY
from .content.bossattacks import MARCH_R as BOSS_MARCH_R
from .content.bossattacks import ROTATION as BOSS_ROTATION
from .content.bossattacks import aim as bossattack_aim
from .content.bossattacks import armour as boss_armour
from .content.bossattacks import damage_for as bossattack_damage
from .content.bossattacks import inside as bossattack_inside
from .content.buildings import (
    BARRACKS,
    BARRICADE,
    BUILD_GAP,
    BUILD_HP_START,
    BUILD_NEAR,
    BUILD_R,
    BUILDING_INDEX,
    BUILDINGS,
    GATE,
    MAX_BUILDINGS,
    PALISADE,
    TOWER,
    WALL_MAX_SEGS,
    WALLS,
    WORKSHOP,
)
from .content.daytime import NIGHT_GOLD, NIGHT_SPEED, clock, is_night
from .content.factions import RULES as FACTION_RULES
from .content.formations import (
    COLUMN,
    FORM_ATTACK,
    FORM_CHARGE,
    FORM_FLANK,
    FORM_SHOT_BACK,
    FORM_SHOT_FRONT,
    FORM_SPEED,
    FORM_TAKEN,
    LINE,
    TESTUDO,
    slot_offsets,
)
from .content.formations import DESCS as FORM_DESCS
from .content.formations import LABELS as FORM_LABELS
from .content.formations import NAMES as FORM_NAMES
from .content.formations import extent as form_extent
from .content.gauges import FACTORS, GAUGE_INDEX, GAUGES
from .content.halls import HALLS, TIER_COST, TIER_TIME
from .content.heroes import DEFAULT_HERO, HEROES
from .content.maps import CLASSIC, CLIFF, MapDef, catalog, ore_warnings, path_warnings, plateau_warnings, reachable
from .content.maps import load as load_map
from .content.research import AI_RESEARCH, REQUIRES, RESEARCH, RESEARCH_INDEX
from .content.research import info as research_info
from .content.sheets import hero_sheets, troop_sheets
from .content.spells import Damage, Dash, Play, Rally, SpellDef
from .content.squads import SQUAD_MEN, men_of
from .content.stats import Stat
from .content.units import (
    BASE_DMG,
    BONUS,
    BURST,
    CHARGE_MULT,  # noqa: F401  (réexporté : multiplicateur de charge par défaut)
    DPS,
    FLY,
    GAUGE_AT,
    GAUGE_MULT,
    GOLD_BY_KIND,
    HEAL_RATE,
    HERO_KIND,
    HP,
    IS_BOSS,
    IS_MONSTER,
    KIND_ABILITIES,
    KIND_CHARGE,
    KIND_FORM,
    KIND_FORMS,
    KIND_GAUGE,
    KIND_INDEX,
    KIND_SIZE,
    KIND_SPREAD,
    KIND_STATS,  # noqa: F401  (réexporté : table BRUTE, la partie lit self.ks)
    MARCH_FIRE,
    MIN_REACH,
    MONSTER_DPS_MULT,
    MONSTER_HP_MULT,
    MONSTER_KINDS,  # noqa: F401  (réexporté)
    MONSTER_SPEED_MULT,
    MORALE_HIT,
    MORALE_TAKEN,
    NK,
    OWN_AIM,
    REACH,
    REG_COST,
    ROOT_MIN,
    SETTLE,
    SHOT_PERIOD,
    SPEED,
    SPLASH_MULT,
    SPLASH_R,
    SPLIT_COUNT,
    SPLIT_KIND,
    SUPPORT,
    TROOP_SPEED_MULT,
    UNITS,
    WORKER_KINDS,
    XP_BY_KIND,
    ZONE,
    tuned_stats,
)
from .hero import Hero

F_FACTORS = (*FACTORS, "fire", "flank", "cool")     # par régiment et par pas (World.f_*) : content/factions/base.py

# Recherches (étape C4) : types d'unités de chaque groupe (content/research.py ; jamais les monstres ni le héros)
_ROLES = np.array([u.role for u in UNITS])
RES_GROUPS = {"all": np.isin(_ROLES, ("melee", "tank", "ranged")), "melee": np.isin(_ROLES, ("melee", "tank")),
              "ranged": (_ROLES == "ranged") & ~ZONE, "zone": (_ROLES == "ranged") & ZONE}

TICK_RATE = 20                 # pas de simulation par seconde
SNAPSHOT_EVERY = 2             # un snapshot réseau tous les 2 ticks = 10 par seconde
CAP = 8192                     # nombre max d'unités (ids sur 16 bits) ; 8 192 depuis le 13/12 (avant 4 096)
W, H = 4800, 3200              # taille de la carte CLASSIQUE (px) ; chaque monde a la sienne : self.w, self.h
CELL = 32                      # case de la grille de navigation
COLS, ROWS = W // CELL, H // CELL
DCELL = 16                     # case de la grille de densité (écartement de la foule)
DCOLS, DROWS = W // DCELL, H // DCELL
POS_SCALE = 8                  # positions envoyées en 1/8 de pixel sur 16 bits (4800 * 8 < 65536) ; une carte plus
                               # grande prend une échelle plus petite (World.pos_scale : 4 jusqu'à 16 000 px)

# Carte : données dans app/maps/*.json (content/maps.py). Constantes ci-dessous = carte CLASSIQUE (défaut, tests).
BASE_X, BASE_Y = CLASSIC.base
BASE_R = 180.0
OBSTACLES = [list(r) for r in CLASSIC.obstacles]
DEPOSITS = list(CLASSIC.deposits)

# Types d'unités : 0-3 soldats du Royaume, 4-7 monstres, 8 cavalier (Royaume), 9-11 Nains (étape 4a). Les données
# (statistiques, prix, or, contres…) sont dans content/units.py ; les numéros des monstres ne bougent pas (protocole) :
# les nouvelles troupes s'ajoutent à la fin.
SWORD, SPEAR, ARCHER, MAGE, RAT, GOBLIN, ORC, BAT, KNIGHT, WARDEN, AXE, GUN = range(12)
# Elfes (19-23) et armée moderne (24-28), à la suite du bestiaire (content/units.py)
SENTINEL, BLADE, WATCHER, ARCANIST, STAG, PISTOL, SMG, HMG, GRENADIER, TANK = range(19, 29)
SERGEANT, RIFLEMAN, SNIPER, MORTAR = range(63, 67)      # escouades modernes (23/12/2026, content/squads.py)
GRUNT, WOLF, JAVELIN, OGRE, WARSHAMAN = range(29, 34)      # horde orque (29-33)
DRUMMER = KIND_INDEX["drummer"]                             # tambours de guerre (orcs, 23/12/2026)
SKELETON, BONESPEAR, GHOUL, REVENANT, NECROMANCER = range(34, 39)         # morts-vivants
LEGIONARY, AUXILIARY, BALLISTA, CATAPHRACT, PRAETORIAN = range(39, 44)    # empire
HUNTER, HORSEARCHER, LIGHTLANCER, KHESHIG, WINDSHAMAN = range(44, 49)     # steppes
BONEARCHER = 59                                                    # archers squelettes, après les ouvriers
HAMMER, ENGINEER, CANNON = range(60, 63)                           # nains (23/12/2026)
COMMISSAR, CRIER, CLERIC = range(67, 70)                           # empire, Royaume (23/12/2026)
TREEWARDEN = 70                                                    # gardiens de l'arbre, elfes (23/12/2026)
LASSO = 71                                                          # steppes : lanceurs de lasso (23/12/2026)
SHAMAN, TROLL, SPITTER, MOTHER, JELLY, WARLORD = range(13, 19)      # bestiaire (étape 4c), après le héros (12)
NEST, CAMPS = nst.NEST, nst.CAMPS   # nid de monstres (content/nests.py) ; types immobiles à raser (reliquaires compris)
WARG, SPIDER = 49, 50                                               # bêtes sauvages (17/12), après les steppes
HERO = HERO_KIND               # 12 : le héros d'un commandant (étape H2)
MONSTER_WEIGHTS = np.array([0.42, 0.37, 0.18, 0.03])

# Régiments
OWNERS = 4
REGS_PER_OWNER = 6
REG_SIZE = 40
FILES = 10                     # soldats par rang
SPACING = 16.0
REG_LINE, REG_ROUT, REG_REFORM, REG_EMPTY = 0, 1, 2, 3   # REG_EMPTY : place libre (régiment disparu / pas créé)
MAX_REGS = 64                  # places de régiments (les ids tiennent sur un octet)
MAX_QUEUE = 8                  # ordres de marche en file d'attente par régiment (Maj + clic droit)
SUPPORT_R = 750.0              # px du QG : soutiens de l'armée de départ (la ligne est à 880, les tireurs à 620)
MAX_REGS_PER_OWNER = 10        # 10 × 40 × 4 = 1 600 soldats max, le reste de CAP est pour les monstres
MARCH_SPEED = 0.8              # le bloc avance à 80 % de la vitesse du soldat (les retardataires rattrapent)
TURN_RATE = 1.5                # rad/s : vitesse à laquelle une ligne pivote en marchant
MORALE_PER_DEATH = 6.0         # ~17 morts rapprochées sur 40 = déroute
MORALE_REGEN = 1.0             # par seconde
# Moral « Total War » (étape 1d) : être attaqué de flanc ou de dos fait perdre du moral en continu (par monstre qui
# frappe, par seconde) ; une déroute fait paniquer les voisins (une seule fois : la chaîne s'éteint d'elle-même) ;
# près du QG le moral remonte plus vite. Une charge (mêlée qui arrive au contact après une course) frappe plus fort.
MORALE_FLANK = 0.12            # moral / s par monstre qui frappe de flanc (60° à 120° de la face)
MORALE_REAR = 0.35             # moral / s par monstre qui frappe de dos (plus de 120°)
PANIC_R = 250.0                # px : un régiment qui se débande fait paniquer ceux dont le centre est à moins
PANIC_HIT = 15.0               # moral perdu d'un coup par les voisins (x 1,5 pour un mixte)
HQ_CALM_R = 500.0              # px : près du QG le moral remonte 2 fois plus vite
CAUSE_MEMORY = 5.0             # s : la raison d'une déroute = la cause qui a coûté le plus de moral récemment
# Régiment CHANCELANT (23/12/2026, docs/PLAN.md § 10, S3.1) : à moral 0 il ne fuit pas tout de suite. Pendant WAVER_TIME
# s il recule vers le QG et se bat mal ; un héros proche, un regain de moral ou un régiment devant lui le SAUVE.
WAVER_TIME = float(os.environ.get("WAVER_TIME", 6.0))   # s ; 0 = débandade immédiate (tests d'avant)
WAVER_MIN = 1.0                # s : pas sauvé avant (sinon on ne le verrait même pas chanceler)
WAVER_SPEED = 14.0             # px / s : recul vers le QG, face à l'ennemi
WAVER_ATK = 0.5                # x dégâts donnés
WAVER_TAKEN = 0.5              # x dégâts reçus : il se replie boucliers levés (sinon il meurt sur place, mesuré)
WAVER_HERO_R = 160.0           # px : un héros (n'importe lequel) à cette distance le sauve
WAVER_COVER_R = 170.0          # px : un régiment allié solide DEVANT lui (à 45° près) à cette distance le sauve
WAVER_RALLY = 10.0             # moral rendu (sort, discours, compétence) qui le sauve
WAVER_MORALE = 35.0            # moral d'un régiment sauvé
SURGE_TIME = 8.0               # s : SURSAUT d'un régiment sauvé
SURGE_ATK, SURGE_TAKEN = 1.25, 0.7
WAVER_AGAIN = 45.0             # s : retombé à 0 avant ce délai, il se débande sans chanceler (un seul sauvetage)
CAUSES = ("pertes", "pris de flanc ou de dos", "panique")
CHARGE_RUN = 1.5               # s de marche avant le contact pour que ce soit une charge
CHARGE_GRACE = 1.0             # s : arrêté depuis plus longtemps, ce n'est plus une charge
CHARGE_TIME = 2.0              # s de coups renforcés après une charge
#                                dégâts pendant une charge : KIND_CHARGE (x 3 par défaut, CHARGE_MULT)
CHARGE_MORALE = 10.0           # moral gagné en chargeant
# Identités de faction (17/12/2026, docs/UNITES.md § 4 bis ; types marqués dans content/units.py). Premiers jets.
KITE_HOLD = 4.0                # steppes : s sans reculer ni harceler avant qu'une IA ne ramène le régiment à son poste
# Nains (23/12/2026, docs/FACTIONS.md) : un régiment qui ne marche pas S'ENRACINE, en 3 crans ; un ordre de marche ou
# une compétence qui les dépense remet à zéro.
ROOT_AT = GAUGES[GAUGE_INDEX["root"]].at     # s sans marcher ; effets des crans : content/gauges.py
CONE_HALF = math.radians(35)   # demi-angle d'une mitraille
CONE_BACK = 60.0               # px : le sommet de l'éventail est derrière les pièces (il couvre tout leur front)
# Particularités par type (étape 4a) : KIND_CHARGE, MORALE_TAKEN, BONUS[attaquant, cible] (content/units.py)

# Factions (étape 4a) : chaque commandant en a une ; elle donne ses casernes (ROSTER_MAX au plus), son armée de
# départ (4 régiments de mêlée devant, 2 de tir derrière), la réserve achetée par l'IA et la garde du QG.
FACTIONS = {
    "royaume": {"roster": (SWORD, SPEAR, ARCHER, MAGE, KNIGHT, CLERIC),
                "start": (SWORD, SPEAR, SPEAR, SWORD, ARCHER, MAGE),
                "reserve": (SPEAR, ARCHER), "guard": ARCHER},
    "nains": {"roster": (WARDEN, AXE, GUN, HAMMER, ENGINEER, CANNON),
              "start": (WARDEN, AXE, HAMMER, WARDEN, GUN, CANNON),
              "reserve": (WARDEN, GUN), "guard": GUN},
    "elfes": {"roster": (SENTINEL, BLADE, WATCHER, ARCANIST, STAG, TREEWARDEN),
              "start": (BLADE, BLADE, STAG, SENTINEL, WATCHER, ARCANIST),
              "reserve": (BLADE, WATCHER), "guard": WATCHER},
    # (toutes ses escouades tirent ; elles sont petites, d'où un plafond plus haut)
    "moderne": {"roster": (RIFLEMAN, SMG, HMG, SNIPER, MORTAR, TANK),
                "start": (RIFLEMAN, TANK, SMG, RIFLEMAN, HMG, MORTAR),
                "reserve": (RIFLEMAN, HMG), "guard": SNIPER, "max_regs": 14},
    "orcs": {"roster": (GRUNT, WOLF, JAVELIN, OGRE, WARSHAMAN, DRUMMER),
             "start": (OGRE, GRUNT, GRUNT, WOLF, JAVELIN, WARSHAMAN),
             "reserve": (GRUNT, DRUMMER), "guard": JAVELIN},
    "undead": {"roster": (SKELETON, BONESPEAR, GHOUL, REVENANT, NECROMANCER, BONEARCHER),
               "start": (REVENANT, SKELETON, BONESPEAR, GHOUL, NECROMANCER, NECROMANCER),
               "reserve": (SKELETON, NECROMANCER), "guard": BONEARCHER},
    "empire": {"roster": (LEGIONARY, COMMISSAR, PRAETORIAN, AUXILIARY, CRIER, BALLISTA),
               "start": (LEGIONARY, PRAETORIAN, LEGIONARY, COMMISSAR, BALLISTA, CRIER),
               "reserve": (LEGIONARY, AUXILIARY), "guard": AUXILIARY},
    "steppes": {"roster": (HUNTER, HORSEARCHER, LIGHTLANCER, KHESHIG, WINDSHAMAN, LASSO),
                "start": (KHESHIG, LIGHTLANCER, LIGHTLANCER, KHESHIG, HORSEARCHER, WINDSHAMAN),
                "reserve": (LIGHTLANCER, HORSEARCHER), "guard": HUNTER},
}
for _f, _w in zip(FACTIONS, WORKER_KINDS, strict=True):       # l'ouvrier de chaque faction (types 51-58, même ordre)
    FACTIONS[_f]["worker"] = _w
ROSTER_MAX = 6
# Casernes (content/halls.py) : types débloqués à chaque niveau par modèle ; l'inverse, type -> (modèle, niveau)
HALL_TIERS = tuple(tuple(KIND_INDEX[u] for u in h.tiers) for h in HALLS)
HALL_OF = {k: (h, t + 1) for h, tiers in enumerate(HALL_TIERS) for t, k in enumerate(tiers)}
for _f in FACTIONS:                                           # modèles de chaque faction (numéros dans HALLS)
    FACTIONS[_f]["halls"] = tuple(h for h, d in enumerate(HALLS) if d.faction == _f)
HALL_SPOTS = 2                 # emplacements de caserne par commandant sur l'anneau du QG (tests, IA)
SPLASH = 0.6                   # un sort de mage touche aussi les monstres de la case de sa cible (x 0,6)
VAMPIRE = 3                    # équipe (`team`) des monstres relevés par Dracula
VAMP_EVERY = 6                 # pas entre deux choix de proie d'un vampire
SPLASH_CELL = 48               # px : taille de la zone touchée
# Tirs VISIBLES (purement visuels : les dégâts restent continus) : un archer / un mage qui a une cible « tire » une
# fois par période (± 25 % selon l'unité, pour désynchroniser les rangs) ; le snapshot envoie (tireur, point visé).
#                                période : SHOT_PERIOD (content/units.py)
MAX_SHOTS = 600                # tirs envoyés au plus par snapshot (au-delà, les plus anciens sont omis)
REFILL_R = 500.0               # px du QG : des survivants y complètent un régiment entamé (= HQ_CALM_R)
ENGAGED_R = 300.0              # px : un ennemi plus proche = régiment au combat
POOL_SPAWN = 0.08              # un survivant reformé toutes les 0,08 s
REG_TIME = 30.0                # s pour sortir un régiment COMPLET, quel que soit son effectif (22/12) : une recrue
#                                toutes les REG_TIME / effectif s (30 soldats : 1 s chacun ; 15 cavaliers : 2 s)

# Économie et casernes (étape 1c)
# Prix d'un régiment par type : REG_COST (content/units.py)
# Or des IA (15/12/2026) : multiplicateur sur TOUT l'or qu'un commandant IA gagne (monstres tués, ouvriers), pour
# qu'elles tiennent seules jusqu'à la vague ~10 et peinent jusqu'à ~15 sans fardeau pour 1 à 3 joueurs
# (variable AI_GOLD_MULT).
AI_GOLD_MULT = float(os.environ.get("AI_GOLD_MULT", 1.0))
# PV des IA (15/12/2026) : les soldats (et le héros) d'un commandant IA encaissent 1 / AI_HP_MULT des dégâts, sans
# toucher à la difficulté des humains ni des monstres. Variable AI_HP_MULT (1 = aucun bonus).
AI_HP_MULT = float(os.environ.get("AI_HP_MULT", 1.0))
START_GOLD = 300.0             # de quoi bâtir une première caserne et former quelques ouvriers
# Revenu de secours (22/12/2026) : or par seconde versé à chaque commandant pendant la partie. Le vrai revenu vient des
# OUVRIERS (content/workers.py) ; ce filet permet seulement à un commandant qui a perdu tous les siens d'en reformer un.
# Variable BASE_INCOME (0 dans les tests de mécanique).
BASE_INCOME = float(os.environ.get("BASE_INCOME", 0.5))
# Casernes de l'armée de départ déjà bâties (tests, essais) ; en jeu, 0 : ce sont les ouvriers qui bâtissent.
PREBUILT = os.environ.get("PREBUILT", "0") == "1"
CHAMPIONS = os.environ.get("CHAMPIONS", "1") == "1"      # mini-boss (0 : aucun ; tests, mesures)
MOBS = os.environ.get("MOBS", "1") == "1"                # porte-pavois, sangliers, trolls des marais dans les vagues
NESTS = os.environ.get("NESTS", "1") == "1"       # 0 : aucun nid de monstres (mesures comparées)
OWNER_NAMES = ("Bleu", "Rouge", "Vert", "Jaune")   # couleur de chaque commandant
AI_HELP = os.environ.get("AI_HELP", "1") == "1"   # 0 : les IA ne se prêtent pas de régiments (mesures comparées)
AUGMENTS = os.environ.get("AUGMENTS", "1") == "1"   # 0 : aucune carte (mesures comparées)
# or d'un monstre tué : GOLD_BY_KIND (content/units.py)
QUEUE_MAX = 5                  # régiments en attente dans la file d'UNE caserne
BARRACKS_R = BASE_R + 95       # les casernes forment un anneau (aplati comme la ligne) autour du QG
MUSTER_R = (BASE_R + 220, BASE_R + 310)   # place d'armes de chaque commandant : 2 rangées de 2 emplacements
MUSTER_SIDE = 62.0             # écart latéral des 2 emplacements d'une rangée (de part et d'autre du milieu)
REFORM_R = BASE_R + 400        # les survivants reformés se rangent au milieu du secteur, plus loin que les recrues ;
#                                la 5e caserne y rassemble aussi ses recrues (l'un attend que l'autre ait dégagé)
MUSTER_FILES = 8               # largeur d'un régiment qui se rassemble (8 x 5 rangs)
MIXED = 255                    # « type » envoyé pour un régiment mixte (plusieurs types de soldats)
MIXED_MORALE = 70.0            # moral maximal d'un régiment mixte (moins soudé qu'un régiment pur)
MIXED_CORE = 0.6               # part d'un même type à partir de laquelle un mixte garde la compétence de ce type
MIXED_TURN = 0.6               # un mixte pivote moins vite (x 0,6)
# Partie : vagues, QG, fin. Une vague = un quota de monstres lâchés par bouffées ; elle est finie quand ils sont tous
# morts (ou arrivés au QG). Pause entre deux vagues ; à la fin (QG tombé ou dernière vague tenue), écran de fin
# puis nouvelle partie.
WAVES = 20
WAVE_BASE = int(os.environ.get("WAVE_BASE", 800))                # monstres de la vague 1
WAVE_GROWTH = int(os.environ.get("WAVE_GROWTH", 400))              # monstres en plus à chaque vague
WAVE_BURST = 100               # monstres lâchés toutes les 0,5 s pendant la vague
FIRST_PAUSE = 20.0             # s avant la vague 1 (le temps de s'installer)
WAVE_PAUSE = 15.0              # s entre deux vagues
HEAL_R = 140.0                  # rayon de soin d'un chaman (px)
HEAL_EVERY = 5                  # le soin est appliqué tous les 5 pas (0,25 s)
SPECIAL_FIRST = {SHAMAN: 3, SPITTER: 2, TROLL: 6, WARG: 3, SPIDER: 4}   # première vague où ces monstres apparaissent
BEAST_SHARE = {WARG: 0.04, SPIDER: 0.06}   # loups et araignées : part de la taille de base de la vague (wave_plan)
FLIER_FIRST = 6                 # première vague avec des volants (17/12 : avant, dès la 1re et des vagues de volants)
FLIER_SHARE = (0.02, 0.04)      # part des volants dans une vague : 2 % à la vague FLIER_FIRST, 4 % à la vague 20
BOSS_WAVES = {5: (MOTHER,), 10: (WARLORD,), 15: (MOTHER, MOTHER), 20: (WARLORD, WARLORD, MOTHER)}   # boss par vague
COLOSSUS = 75                  # Colosse de pierre (24/12/2026)
LICH, PHYLACTERY, RISEN = li.LICH, li.PHYLACTERY, li.RISEN      # Roi-liche, ses reliquaires, ceux qu'il relève
WORM, UNDER = sw.WORM, sw.UNDER                     # Ver des sables ; équipe d'un ver sous terre (intouchable)
DRAGON = dr.DRAGON                                 # Dragon de cendre, boss final
ROOTED = np.array([CAMPS[k] or (k in BOSS_BODIES and BOSS_BODIES[k].march == 0) for k in range(NK)])   # ne bouge pas
HAS_BODY = np.array([k in BOSS_BODIES for k in range(NK)])
SIEGE = np.array([BOSS_BODIES[k].siege if k in BOSS_BODIES else 1.0 for k in range(NK)])   # dégâts aux bâtiments
FINAL_SIEGE = 0.25             # un boss de la DERNIÈRE vague reste au château et le frappe : base_dmg x cela / s
# Boss tirés au sort au début de la partie, cachés jusqu'à la pause d'avant (0 : toujours BOSS_WAVES ; tests, mesures)
BOSS_DRAW = os.environ.get("BOSS_DRAW", "1") == "1"
WAVE_FOCUS = 0.65              # part des bouffées d'une vague qui sortent de son arrivée PRINCIPALE (17/12/2026) :
                               # chaque vague attaque surtout un côté, jamais le même deux fois de suite, annoncé
                               # pendant la pause qui la précède (game.focus) : les joueurs déplacent leurs troupes
WAVE_TIMEOUT = 90.0            # s après le dernier monstre lâché : la pause démarre même s'il reste des traînards
END_PAUSE = 20.0               # s d'écran de fin avant la nouvelle partie (sans salon seulement : au salon, les
                               # joueurs choisissent : « Rejouer » ou « Retour au salon »)
BASE_HP = 300.0                # points de vie du QG
# PV de QG perdus par monstre arrivé : BASE_DMG (content/units.py)
PHASE_PAUSE, PHASE_WAVE, PHASE_WON, PHASE_LOST = "pause", "wave", "won", "lost"
# SESSION DE JEU (17/12/2026) : le salon est une salle d'attente SANS minuterie : rien ne bouge, on y choisit sa
# faction, son héros et la carte, et un joueur assis lance la partie (`start_game`). En partie, un joueur assis peut
# l'arrêter (`stop_game` : retour au salon) ou la relancer (`restart_game`). À la fin (victoire / défaite) on reste sur
# l'écran de fin jusqu'à ce choix. Si plus aucun joueur n'est assis pendant EMPTY_RESET s, la partie en cours est
# abandonnée : le suivant arrive au salon, pas au milieu d'une vague.
PHASE_LOBBY = "lobby"
EMPTY_RESET = 30.0
DEP_R = 44.0                   # px : place gardée libre autour d'un gisement (les ouvriers piochent tout autour)
ORE_RING = 32.0                # px : distance au centre du gisement où se tient un ouvrier qui pioche
W_STUCK = 1.5                  # s sans s'approcher de son but avant qu'un ouvrier cherche un autre chemin
AI_WORKERS = 10                # ouvriers qu'une IA cherche à garder
AI_WORKERS_FIRST = 6           # ... dont tant avant même de remplacer ses régiments perdus
AI_BARRACKS_AT = 350.0         # or à partir duquel une IA bâtit une caserne dont elle n'a pas besoin tout de suite
AI_UPGRADE_SPARE = 250.0       # or qu'une IA garde en plus du prix d'une amélioration qui ne presse pas
AI_RICH = 800.0                # or à partir duquel une IA est « riche » (garde du QG, 2e caserne, tours, atelier)
AI_TOWERS = 2                  # tours qu'une IA riche bâtit devant son secteur (étape C2), après la garde
TOWER_SHOT = 0xFFFF            # tir visible d'une tour : tireur = TOWER_SHOT - place du bâtiment (jamais une unité)
AI_WORKSHOP_AT = AI_RICH + 400.0   # or à partir duquel une IA bâtit son atelier (étape C4), après ses tours
AI_RESEARCH_AT = AI_RICH       # ... et à partir duquel elle lance une recherche (ordre : research.AI_RESEARCH)
AI_GUARDS = 2                  # régiments d'archers de la garde du QG qu'une IA riche achète (contre les volants)
# Garnison d'un plateau par l'IA (22/12/2026) : un régiment de tireurs au bord qui domine la route, un de mêlée en haut
# de la rampe. Elle REMPLACE la réserve dans les secteurs qui ont un plateau utile (mesuré : en plus de la réserve, les
# lignes manquent d'or et l'IA perd plus tôt).
AI_HIGH = int(os.environ.get("AI_HIGH", 1))   # 0 : l'IA ignore les plateaux
AI_HIGH_RANGE = 2200.0         # px : distance maximale du QG au poste des tireurs
AI_HIGH_MIN = 256.0            # px de route au moins à portée (une des 5 files), sinon le plateau ne sert à rien
AI_HIGH_EDGE = CLIFF + 48.0    # px : retrait du centre du régiment de tireurs par rapport au bord du plateau
POST_LINE, POST_RESERVE, POST_HIGH = 0, 1, 2   # rang d'un poste IA : la ligne, la réserve, la garnison d'un plateau
GUARD_R = BASE_R + 160         # px : demi-cercle de la garde, derrière le QG (côté opposé à la horde)
AI_REINFORCE_AT = 8            # l'IA complète un régiment à qui il manque au moins 8 soldats
AI_REFORM_AT = 20              # l'IA reforme dès que son dépôt compte 20 survivants
MUSTER_CLEAR = 70.0            # un emplacement est libre si aucun autre régiment n'a son centre à moins de 70 px

# Animation envoyée au client (2 bits)
ANIM_IDLE, ANIM_WALK, ANIM_ATTACK, ANIM_ROUT = range(4)

SNAP_DTYPE = np.dtype([("id", "<u2"), ("x", "<u2"), ("y", "<u2"), ("kind", "u1"), ("flags", "u1")])
KIND_VAMPIRE = 0x80            # bit 7 du TYPE d'une unité envoyée : vampire de Dracula, ou, sur un type de SOLDAT, un
#                                révolté de l'Empire (protocol.js)
FLAG_JUMP = 0x80               # flags d'une unité envoyée en entier dans un delta : elle a sauté (pas une nouvelle)
# Tir visible (6 o) : id du tireur, point visé en px. Bloc final de chaque snapshot : nombre (u16) puis les tirs.
SHOT_DTYPE = np.dtype([("id", "<u2"), ("x", "<u2"), ("y", "<u2")])
HEADER = np.dtype([("type", "u1"), ("nreg", "u1"), ("count", "<u2"), ("tick", "<u4"), ("sim_ms", "<f4"),
                   ("leaks", "<u4")])
# Régiment (19 o ; seuls les régiments existants sont envoyés) : id (place 0-63), état (bits 0-1) + « en marche »
# (bit 2), moral, vivants, survivants au QG, commandant, type, orientation et orientation visée (1/256 de tour),
# largeur et largeur visée, centre du 1er rang et objectif (px).
REG_DTYPE = np.dtype([("id", "u1"), ("state", "u1"), ("morale", "u1"), ("alive", "u1"), ("pool", "u1"), ("owner", "u1"),
                      ("kind", "u1"), ("face", "u1"), ("tface", "u1"), ("files", "u1"), ("tfiles", "u1"),
                      ("cx", "<u2"), ("cy", "<u2"), ("tx", "<u2"), ("ty", "<u2")])

# Horde (étape 1b)
FLOW_BLUR = 3                  # lissages 3×3 de la direction (plus = nappe plus étalée, virages plus mous)
FLOW_EVERY = 10                # la carte de flux (cible = QG + soldats) est recalculée toutes les 0,5 s
WALL_MARGIN = 2                # cases « chères » autour des obstacles (la horde ne longe plus les murs)
WALL_COST = 3
PALISADE_COST = 40             # coût d'une case de palissade pour la carte de flux (la horde cherche une ouverture)
BLD_GRID_RING = 2              # bâtiments frappés : grille de CELL px, lue sur 5 x 5 cases autour de chaque monstre
CROWD_PUSH = 60.0              # écartement par densité (soldats)
CROWD_PUSH_MONSTER = 200.0     # écartement par densité (monstres : plus fort, pour une nappe et non des files)
CROWD_PUSH_MAX = 120.0         # px/s : plafond de la poussée (un pas reste plus court que l'épaisseur de la ligne)
SOLDIER_REPEL = 0.8            # les soldats repoussent un monstre au plus à 0,8 x sa vitesse : il finit par arriver
MAX_UNIT_SPEED = 150.0         # px/s : vitesse totale max (marche + poussée), sous la limite du protocole
SWAY = 0.45                    # rad : chaque monstre oscille autour du flux (décalage latéral propre)
# Chemins tracés à la main (cartes avec `paths`, voir content/maps.py) : plus de carte de flux recalculée en partie
PATH_LOOK = 120.0              # px : un monstre vise le point du chemin situé à cette distance devant lui
PATH_TURN = 40.0               # px : il passe au segment suivant à cette distance du bout du segment
PATH_END = 40.0                # px : au bout du dernier segment il quitte le chemin (carte fixe vers le QG)
PATH_LANE = 0.45               # écart latéral de chacun : ± cette part de la largeur du couloir (tirage uniforme)
AGGRO_R = 360.0                # px : un monstre quitte son chemin pour un soldat en ligne ou un ouvrier à moins de ça
AGGRO_CELL = 384               # grille de la recherche d'aggro (>= AGGRO_R : 9 cases suffisent)
# Poursuite (22/12/2026) : un monstre touché par un tireur (ou qui voit un soldat hors d'atteinte) va le chercher en
# FAISANT LE TOUR : il descend une carte des distances À PIED vers les soldats en ligne (rampes, contournements)
CHASE_R = 2400.0               # px À PIED : au-delà il renonce et reprend sa route
CHASE_TIME = 40.0              # s de poursuite après le dernier tir reçu : LONG exprès. Pendant le détour il sort de
#                                la portée des tireurs ; s'il oubliait en route, il reviendrait se faire tirer dessus
CHASE_CELLS = 40_000           # au-delà (fenêtre de 200 x 200 cases), la carte de poursuite passe en cases de 64 px
CHASE_WALL = 4                 # coût d'une case de palissade pour elle : on vient l'abattre, elle ne protège pas
CHASE_EVERY = 10               # la carte de poursuite est refaite toutes les 0,5 s, seulement si quelqu'un poursuit
# Hauteur (plateaux des cartes, content/maps.py)
HIGH_REACH = 1.25              # portée des tireurs (et des tours) postés sur un plateau
HIGH_COVER = 0.7               # dégâts d'un tir venu d'en bas contre une cible sur un plateau (dans les deux camps)
STRAGGLE_SLOW = 0.35           # le bloc ralentit à cette part de son pas tant que ses soldats montent la rampe
OCELL = 4                      # grille d'occupation des soldats (mur que les monstres au sol ne traversent pas)
OCOLS, OROWS = W // OCELL, H // OCELL
BLOCK_R = 16.0                 # px : un monstre au sol s'arrête à ~16 px d'un soldat (portée mini des monstres : 18)
HOLD_SPEED = 30.0              # px/s : un soldat au corps à corps revient à sa place sans quitter le combat
# Régiments solides (étape 1b)
SEP_R = 14.0                   # px : deux soldats de régiments différents ne s'approchent pas plus près
SEP_PUSH = 90.0                # px/s : force de l'écartement entre soldats de régiments différents
RUFFLE_R = 75.0                # px : un héros volant (Drake) bouscule les soldats à moins de cette distance...
RUFFLE_PUSH = 110.0            # ... px/s sous son ventre (nul au bord)...
RUFFLE_MAX = 30.0              # ... jusqu'à cet écart avec leur place dans le rang (px)
FOOT_MARGIN = 6.0              # px : marge autour de l'empreinte (rectangle) d'un régiment
STEER = (0.5, 1.0, 1.57, 2.1)  # rad : écarts de cap essayés (des deux côtés, jusqu'à reculer un peu) pour contourner
STUCK_WAIT = 3.0               # s sans se rapprocher du but : le régiment passe en force (les soldats s'écartent)
AI_ABILITY_RANGE = 160.0        # l'IA lance une compétence de troupe quand des monstres sont à moins de 160 px...
AI_ABILITY_MIN = 8              # ... au moins 8 d'entre eux
AI_ROOT_HURT = 60.0             # moral sous lequel l'IA dépense ses crans sans attendre le 3e
AI_EVERY = 10                 # l'IA des commandants sans joueur réfléchit toutes les 0,5 s
SUPPORT_KINDS = {DRUMMER}      # troupes de soutien : une IA ne les prend jamais en remplacement d'un autre type
AI_COVER_RANGE = 600.0         # px : distance max à laquelle un régiment IA de la ligne va boucher une brèche
AI_RESERVE_N = 2               # réserve d'un commandant IA (achetée avec son or), entre ses deux lignes (types :
#                                FACTIONS[…]["reserve"])
RESERVE_R = 720.0              # px : rayon des postes de réserve (ligne de tir à 620, mêlée à 880)
AI_RESERVE_RANGE = 1400.0      # px : une réserve va boucher toute brèche (mêlée OU tir) jusqu'à cette distance
PATH_MARGIN = 2                # cases ajoutées autour des obstacles pour le chemin du centre d'un régiment
EJECT_SPEED = 60.0             # px/s : vitesse à laquelle un monstre pris « dans » la ligne en ressort, à reculons
# Héros (étape H2) : chaque commandant (joueur ou IA) a UN héros, régiment d'un seul homme de type HERO, dans une place
# réservée juste après l'armée de départ (HERO_REGS + commandant), hors du plafond MAX_REGS_PER_OWNER. Il passe dans
# le flux binaire comme les autres régiments, reçoit l'ordre `line`, et la horde le vise comme un soldat en ligne.
# Immunisé au moral (jamais de déroute), ignoré par l'IA des régiments, le dépôt, « Compléter » et « Reformer ».
# Mort : son régiment RESTE, à l'état REG_REFORM avec 0 vivant ; il réapparaît au QG après
# HERO_RESPAWN_MIN + (vague - 1) x (HERO_RESPAWN_MAX - HERO_RESPAWN_MIN) / 19 s, ou dès la fin de la vague.
HERO_REGS = OWNERS * REGS_PER_OWNER   # place du héros du commandant o : HERO_REGS + o
HERO_RESPAWN_MIN = 15.0        # s : délai de réapparition à la vague 1 (et pendant la pause qui la précède)...
HERO_RESPAWN_MAX = 60.0        # ... et à la vague 20
HERO_REGEN = 0.05              # part des PV max ET du mana max regagnée par seconde près du QG
HERO_REGEN_R = 400.0           # px : zone de soin autour du QG (le château : 180 ; les lignes sont plus loin)
HERO_SPAWN_R = BASE_R + 50     # px : il (ré)apparaît à cette distance du QG, au milieu du secteur de son commandant
HERO_TURN = 12.0               # rad/s : un homme seul pivote presque sur place
HERO_BEHIND = 40.0             # px : envoyé avec des régiments tracés en ligne, il se place derrière le milieu
AI_HERO_BACK = 120.0           # px : le héros IA se tient à cette distance derrière le milieu de ses lignes (côté QG)
AI_HERO_FLEE = 0.5             # sous cette part de ses PV, le héros IA rentre au QG...
AI_HERO_HEALED = 0.9           # ... et y reste jusqu'à cette part
AI_HERO_WHIRL = 5              # le héros IA lance son sort de zone autour de lui dès ce nombre de monstres touchés
AI_HERO_SMITE = 12             # ... et son sort de zone ciblé sur un groupe d'au moins ce nombre de monstres
TAUNT_REACH = 24.0             # px ajoutés à la portée d'un monstre provoqué contre le héros qui l'a provoqué
AI_RESCUE_R = 600.0            # px : un héros IA va sauver un régiment chancelant (à n'importe qui) jusque-là
AI_HERO_MOVE = 40.0            # px : l'IA ne redonne un ordre au héros que si son point visé a bougé d'au moins cela

NEIGH = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
_DIRS8 = [d for d in NEIGH if d != (0, 0)]
_DIRS8_UX = np.array([ox / math.hypot(ox, oy) for ox, oy in _DIRS8])
_DIRS8_UY = np.array([oy / math.hypot(ox, oy) for ox, oy in _DIRS8])
_BR = math.ceil(BLOCK_R / OCELL)


def _disc_flat(orows: int) -> np.ndarray:
    """Décalages « à plat » des cases d'un disque de rayon BLOCK_R dans une grille d'occupation de `orows` lignes."""
    return np.array([ox * (orows + 2 * _BR) + oy for ox in range(-_BR, _BR + 1) for oy in range(-_BR, _BR + 1)
                     if math.hypot(ox, oy) * OCELL <= BLOCK_R])


def _occ_index(x: np.ndarray, y: np.ndarray, orows: int = OROWS) -> np.ndarray:
    """Indice « à plat » dans la grille d'occupation (avec sa bordure de _BR cases)."""
    cx = (x // OCELL).astype(np.int64) + _BR
    cy = (y // OCELL).astype(np.int64) + _BR
    return cx * (orows + 2 * _BR) + cy


# Bornes (min, max) des paramètres de partie : validées par World.set_params, envoyées au client (`hello.params`)
PARAM_LIMITS: dict[str, tuple[float, float]] = {
    "monster_hp": (0.5, 8.0), "monster_dps": (0.3, 6.0), "monster_speed": (0.3, 1.5), "troop_speed": (0.4, 1.5),
    "ai_gold": (0.0, 10.0), "ai_hp": (0.5, 8.0), "difficulty": (0.2, 3.0),
}


@dataclass
class Settings:
    monsters: int = 2000       # monstres vivants au plus (horde sans fin : nombre visé, réalimenté en continu)
    seed: int = 1
    waves: int = WAVES         # nombre de vagues à tenir pour gagner ; 0 = horde sans fin (mesures, banc)
    factions: tuple[str, ...] = ("royaume",) * OWNERS   # faction de départ de chaque commandant
    difficulty: float = 1.0    # multiplie la taille des vagues
    lobby: bool = False        # salon avant chaque partie (serveur réel) ; False = la partie démarre tout de suite
    map: str = CLASSIC.id      # carte (fichier app/maps/<map>.json)
    # Paramètres de partie (15/12/2026), réglables au salon (message `params`) ; valeurs par défaut = variables d'env.
    monster_hp: float = MONSTER_HP_MULT        # x PV des monstres
    monster_dps: float = MONSTER_DPS_MULT      # x dégâts des monstres
    monster_speed: float = MONSTER_SPEED_MULT  # x vitesse des monstres
    troop_speed: float = TROOP_SPEED_MULT      # x vitesse des troupes et des héros
    ai_gold: float = AI_GOLD_MULT              # x or gagné par les commandants IA
    ai_hp: float = AI_HP_MULT                  # PV des soldats IA (dégâts reçus / ai_hp)
    workers: int = wk.START_WORKERS            # ouvriers de chaque commandant au départ, déjà à la récolte
    augments: bool = AUGMENTS                  # choix de cartes entre les vagues (content/augments.py)
    ai_help: bool = AI_HELP                    # les IA se prêtent des régiments (content/aihelp.py)
    nests: bool = NESTS                        # nids de monstres (content/nests.py)
    champions: bool = CHAMPIONS                # mini-boss (content/champions.py)
    mobs: bool = MOBS                          # monstres à particularité dans les vagues (content/mobs.py)
    prebuilt: bool = PREBUILT                  # casernes de l'armée de départ déjà bâties (tests, essais)


def _dilate(mask: np.ndarray, r: int) -> np.ndarray:
    """Agrandit une zone booléenne de `r` cases dans toutes les directions (carré)."""
    out = mask.copy()
    pad = np.pad(mask, r)
    n, m = mask.shape
    for ox in range(-r, r + 1):
        for oy in range(-r, r + 1):
            out |= pad[r + ox:r + ox + n, r + oy:r + oy + m]
    return out


def _nav_cost(blocked: np.ndarray) -> np.ndarray:
    """Coût de passage d'une case pour Dijkstra : 0 = mur, WALL_COST le long des murs, 1 ailleurs.

    Rendre le bord des obstacles un peu « cher » évite que toute la horde colle aux murs (les « rivières »)."""
    near = _dilate(blocked, WALL_MARGIN)
    return np.where(blocked, 0, np.where(near, WALL_COST, 1)).astype(np.int8)


def _base_sources(x: float = BASE_X, y: float = BASE_Y, shape: tuple[int, int] = (COLS, ROWS)) -> np.ndarray:
    src = np.zeros(shape, dtype=bool)
    bx, by = int(x // CELL), int(y // CELL)
    src[bx - 2:bx + 3, by - 2:by + 3] = True
    return src


def _sample(field_x: np.ndarray, field_y: np.ndarray, x: np.ndarray, y: np.ndarray):
    """Lecture d'une carte de flux en INTERPOLATION BILINÉAIRE : la direction varie continûment à l'intérieur
    d'une case (mélange des 4 cases voisines selon la position), au lieu de sauter d'une case à l'autre."""
    COLS, ROWS = field_x.shape  # noqa: N806 (mêmes noms que les constantes de la carte classique)
    u = x / CELL - 0.5
    v = y / CELL - 0.5
    i0 = np.floor(u).astype(np.int64)
    j0 = np.floor(v).astype(np.int64)
    fu, fv = u - i0, v - j0
    i0c, i1c = np.clip(i0, 0, COLS - 1), np.clip(i0 + 1, 0, COLS - 1)
    j0c, j1c = np.clip(j0, 0, ROWS - 1), np.clip(j0 + 1, 0, ROWS - 1)
    w00, w10 = (1 - fu) * (1 - fv), fu * (1 - fv)
    w01, w11 = (1 - fu) * fv, fu * fv
    ox = w00 * field_x[i0c, j0c] + w10 * field_x[i1c, j0c] + w01 * field_x[i0c, j1c] + w11 * field_x[i1c, j1c]
    oy = w00 * field_y[i0c, j0c] + w10 * field_y[i1c, j0c] + w01 * field_y[i0c, j1c] + w11 * field_y[i1c, j1c]
    return ox, oy


def _far_at(far: np.ndarray, c0: int, r0: int, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Distance à pied lue dans un morceau de carte (son 1er coin : case c0, r0)."""
    return far[np.clip((x // CELL).astype(np.int64) - c0, 0, far.shape[0] - 1),
               np.clip((y // CELL).astype(np.int64) - r0, 0, far.shape[1] - 1)]


def _flow_field(cost: np.ndarray, sources: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Carte de flux : distances vers la source la plus proche (Dijkstra à plusieurs départs) + direction LISSÉE.

    1. Direction = PENTE de la carte des distances (gradient) : des angles continus. (Prendre « la case voisine la
       plus proche » ne donne que 8 directions par grandes zones, et la horde converge en files sur les frontières
       entre zones.)
    2. Puis FLOW_BLUR lissages 3×3, renormalisés : le champ tourne en douceur, la horde avance en nappe.
    La direction « case voisine » sert de secours (cases sans pente, et pour ne jamais pointer dans un mur)."""
    COLS, ROWS = cost.shape  # noqa: N806
    dist = tcod.path.maxarray((COLS, ROWS), dtype=np.int32)
    dist[sources & (cost > 0)] = 0
    tcod.path.dijkstra2d(dist, cost, 2, 3, out=dist)
    big = np.iinfo(np.int32).max
    pad = np.pad(dist, 1, constant_values=big)
    # Les 8 voisines empilées, puis un seul argmin : direction vers la plus proche d'une source
    stack = np.stack([pad[1 + ox:1 + ox + COLS, 1 + oy:1 + oy + ROWS] for ox, oy in _DIRS8])
    pick = np.argmin(stack, axis=0)
    dx = _DIRS8_UX[pick]
    dy = _DIRS8_UY[pick]
    bad = (cost == 0) | (dist == big)
    still = (dist == 0) | bad
    dx[still] = 0.0
    dy[still] = 0.0
    d = dist.astype(np.float64)
    d[bad] = d[~bad].max() + 50.0 if (~bad).any() else 0.0      # les murs « montent » : la pente s'en écarte
    gx, gy = np.gradient(d)
    n = np.hypot(gx, gy)
    ok = (n > 1e-6) & ~still
    fx = np.where(ok, -gx / np.maximum(n, 1e-6), dx)
    fy = np.where(ok, -gy / np.maximum(n, 1e-6), dy)
    for _ in range(FLOW_BLUR):
        px, py = np.pad(fx, 1), np.pad(fy, 1)
        sx = sum(px[1 + ox:1 + ox + COLS, 1 + oy:1 + oy + ROWS] for ox, oy in NEIGH)
        sy = sum(py[1 + ox:1 + ox + COLS, 1 + oy:1 + oy + ROWS] for ox, oy in NEIGH)
        n = np.hypot(sx, sy)
        ok = (n > 1e-6) & ~still
        fx = np.where(ok, sx / np.maximum(n, 1e-6), fx)
        fy = np.where(ok, sy / np.maximum(n, 1e-6), fy)
    # Un lissage qui pointerait droit dans un mur voisin : on garde alors la direction brute
    tx = np.clip(np.arange(COLS)[:, None] + np.round(fx).astype(np.int64), 0, COLS - 1)
    ty = np.clip(np.arange(ROWS)[None, :] + np.round(fy).astype(np.int64), 0, ROWS - 1)
    into_wall = cost[tx, ty] == 0
    fx = np.where(into_wall, dx, fx)
    fy = np.where(into_wall, dy, fy)
    return dist, fx, fy


def _apart(x, y, grp, idx, radius, cell, w: float = W, h: float = H) -> tuple[np.ndarray, np.ndarray]:
    """Écartement entre unités de GROUPES différents (ici : régiments) : pour chaque unité de `idx`, somme des
    directions « loin du voisin » pondérées par (1 - d / radius). Même grille « une unité par case » que
    _nearest_in_reach (9 cases lues), donc vectorisé."""
    px = np.zeros(len(idx))
    py = np.zeros(len(idx))
    if len(idx) < 2:
        return px, py
    cols, rows = int(w // cell) + 3, int(h // cell) + 3
    table = np.full(cols * rows, -1, dtype=np.int64)
    cx = (x[idx] // cell).astype(np.int64) + 1
    cy = (y[idx] // cell).astype(np.int64) + 1
    table[cx * rows + cy] = idx
    sx, sy, g = x[idx], y[idx], grp[idx]
    for ox, oy in NEIGH:
        cand = table[(cx + ox) * rows + cy + oy]
        c = np.maximum(cand, 0)
        dx, dy = sx - x[c], sy - y[c]
        d = np.hypot(dx, dy)
        m = (cand >= 0) & (grp[c] != g) & (d < radius) & (d > 1e-6)
        f = np.where(m, (1.0 - d / radius) / np.maximum(d, 1e-6), 0.0)
        px += dx * f
        py += dy * f
    return px, py


def _obb(cx: float, cy: float, face: float, files: int, alive: int, form: int = LINE, gap: float = SPACING) -> tuple:
    """Empreinte d'un régiment : rectangle orienté (centre, axes, demi-côtés) qui contient sa formation. Le 1er rang
    est à l'avant (cx, cy), les rangs suivants derrière."""
    width, depth, _ = form_extent(form, files, alive, gap)
    half_w = width / 2 + FOOT_MARGIN
    half_d = depth / 2 + FOOT_MARGIN
    c, s = math.cos(face), math.sin(face)
    back = depth / 2
    return (cx - back * c, cy - back * s, c, s, half_d, half_w)


def _obb_depth(a: tuple, b: tuple) -> float:
    """De combien deux rectangles orientés se recouvrent (en px ; <= 0 : ils sont séparés). Théorème des axes
    séparateurs : on projette les deux rectangles sur leurs 4 axes ; le plus petit chevauchement est la profondeur."""
    ax, ay, ac, as_, ad, aw = a
    bx, by, bc, bs, bd, bw = b
    tx, ty = bx - ax, by - ay
    depth = math.inf
    for ux, uy in ((ac, as_), (-as_, ac), (bc, bs), (-bs, bc)):
        ra = ad * abs(ac * ux + as_ * uy) + aw * abs(-as_ * ux + ac * uy)
        rb = bd * abs(bc * ux + bs * uy) + bw * abs(-bs * ux + bc * uy)
        depth = min(depth, ra + rb - abs(tx * ux + ty * uy))
    return depth


def _obb_overlap(a: tuple, b: tuple) -> bool:
    return _obb_depth(a, b) > 0


def _line_clear(grid: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> bool:
    """Le segment (x0, y0) -> (x1, y1) ne traverse aucune case de coût 0 ?"""
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) // 2) + 2)      # un point tous les 2 px : pas de coin mordu
    xs = np.linspace(x0, x1, n)
    ys = np.linspace(y0, y1, n)
    i = np.clip((xs // CELL).astype(np.int64), 0, grid.shape[0] - 1)
    j = np.clip((ys // CELL).astype(np.int64), 0, grid.shape[1] - 1)
    return bool((grid[i, j] > 0).all())


def _clear_part(grid: np.ndarray, x0, y0, x1, y1, step: float = 24.0) -> np.ndarray:
    """Pour chaque segment (x0, y0) -> (x1, y1) : part (0 à 1) parcourue avant la 1re case vraie de `grid` (1 = voie
    libre). Vectorisé : un point tous les `step` px au plus (moins que l'épaisseur d'une falaise)."""
    dx, dy = x1 - x0, y1 - y0
    out = np.ones(len(dx))
    if not len(dx):
        return out
    # En cases ; bouts gardés dans la carte, donc tous les points intermédiaires aussi (pas de clip par point)
    cols, rows = grid.shape
    u0, v0 = np.clip(x0 / CELL, 0, cols - 1e-6), np.clip(y0 / CELL, 0, rows - 1e-6)
    du, dv = np.clip(x1 / CELL, 0, cols - 1e-6) - u0, np.clip(y1 / CELL, 0, rows - 1e-6) - v0
    n = min(200, int(np.hypot(dx, dy).max() // step) + 2)
    flat = grid.ravel()
    for k in range(n, 0, -1):                                 # du bout vers le départ : la 1re case fermée gagne
        t = k / n
        out[flat[(u0 + du * t).astype(np.int32) * rows + (v0 + dv * t).astype(np.int32)]] = (k - 1) / n
    return out


def _nearest_in_reach(x, y, src, reach, tgt, cell, w: float = W, h: float = H, rings: int = 1,
                      least=0.0) -> np.ndarray:
    """Pour chaque unité de `src`, une unité de `tgt` à portée (et pas plus près que `least`) ou -1.

    Grille « case -> une unité de cette case » (la dernière écrite), puis lecture de la case et de ses voisines à
    `rings` cases (9 lectures pour 1, 81 pour 4) : on garde la plus proche. Approximation assumée (une seule candidate
    par case) mais tout est vectorisé. `rings` doit couvrir la portée : rings x cell >= reach.
    """
    out = np.full(len(src), -1, dtype=np.int64)
    if len(src) == 0 or len(tgt) == 0:
        return out
    cols, rows = int(w // cell) + 1 + 2 * rings, int(h // cell) + 1 + 2 * rings
    table = np.full(cols * rows, -1, dtype=np.int64)
    table[((x[tgt] // cell).astype(np.int64) + rings) * rows + (y[tgt] // cell).astype(np.int64) + rings] = tgt
    sx, sy = x[src], y[src]
    cx = (sx // cell).astype(np.int64) + rings
    cy = (sy // cell).astype(np.int64) + rings
    best = np.full(len(src), np.inf)
    r2, lo2 = reach * reach, least * least
    near = NEIGH if rings == 1 else [(i, j) for i in range(-rings, rings + 1) for j in range(-rings, rings + 1)]
    for ox, oy in near:
        cand = table[(cx + ox) * rows + cy + oy]          # marge de `rings` cases : jamais hors table
        c = np.maximum(cand, 0)
        d2 = (x[c] - sx) ** 2 + (y[c] - sy) ** 2
        better = (cand >= 0) & (d2 < best) & (d2 <= r2) & (d2 >= lo2)
        best = np.where(better, d2, best)
        out = np.where(better, cand, out)
    return out


def _barracks(m: MapDef = CLASSIC) -> list[tuple[float, float, int, int]]:
    """Casernes : HALL_SPOTS emplacements par commandant (un par modèle de sa faction), en anneau autour
    du QG, chacune dans le secteur de son commandant (même découpage de l'arc que la ligne de départ).
    (x, y, commandant, emplacement)."""
    out = []
    for owner in range(OWNERS):
        for k in range(HALL_SPOTS):
            ang = m.angle((owner * HALL_SPOTS + k + 0.5) / (OWNERS * HALL_SPOTS))
            out.append((*m.at(ang, BARRACKS_R, 1.3), owner, k))
    return out


def wave_plan(n: int, difficulty: float = 1.0, mobs: bool = False) -> tuple[str, int, np.ndarray]:
    """Vague n (1..) : (nom, nombre de monstres, proportions rat / gobelin / orc / chauve-souris).

    Les proportions glissent de « rats et gobelins » vers les orcs au fil des vagues ; toutes les 5 vagues une NUÉE
    (rats, 1,5 fois plus nombreux). Les VOLANTS (harcèlement de l'arrière) n'arrivent qu'à partir de FLIER_FIRST, en
    petit nombre (FLIER_SHARE), jamais dans une nuée. `mobs` : les monstres à particularité (content/mobs.py) prennent
    la place de rats et de gobelins de même valeur en or (au plus 60 % d'entre eux)."""
    late = n > el.TOP                                      # partie continuée : composition de la vague TOP, taille fixe
    u = min(1.0, (n - 1) / 19)
    ground = np.array([0.45, 0.40, 0.10]) * (1 - u) + np.array([0.35, 0.35, 0.30]) * u
    count = WAVE_BASE + WAVE_GROWTH * (n - 1)
    name = "Vague"
    fly = 0.0
    if n >= FLIER_FIRST:
        v = min(1.0, (n - FLIER_FIRST) / max(1, WAVES - FLIER_FIRST))
        fly = FLIER_SHARE[0] + (FLIER_SHARE[1] - FLIER_SHARE[0]) * v
    if late:
        count = el.SIZE
    elif n % 5 == 0:
        name, count, ground, fly = "Nuée", int(count * 1.5), np.array([0.85, 0.10, 0.05]), 0.0
    w = np.append(ground / ground.sum() * (1 - fly), fly)
    if mobs and (gone := sum(mb.VALUE[k] * c for k, c in mb.counts(n, _late(n)).items())):
        left = w * count                                   # un rat (1 or) et un gobelin (2 or) à la fois
        left[:2] -= min(gone / 3, 0.6 * float(left[:2].min()))
        count, w = int(round(left.sum())), left / left.sum()
    return name, int(round(count * difficulty)), w


def _late(n: int) -> float:
    """Part gardée des monstres spéciaux après la vague TOP : ils suivent la taille des vagues, qui est réduite."""
    return min(1.0, el.SIZE / (WAVE_BASE + WAVE_GROWTH * (el.TOP - 1))) if n > el.TOP else 1.0


def draw_bosses(rng: np.random.Generator) -> dict[int, tuple[int, ...]]:
    """Boss de la partie, par vague (docs/FICHES_BOSS.md). Vague 15 : le premier boss qui n'est pas sorti à la vague 5,
    avec celui qui n'est pas sorti à la vague 10 ; ou, une fois sur deux, le Roi-liche seul. Vague 20 : le Dragon
    de cendre."""
    first, other = (MOTHER, COLOSSUS) if rng.random() < 0.5 else (COLOSSUS, MOTHER)
    tenth, spare = (WARLORD, WORM) if rng.random() < 0.5 else (WORM, WARLORD)
    return {**BOSS_WAVES, 5: (first,), 10: (tenth,), 15: (LICH,) if rng.random() < 0.5 else (other, spare),
            20: (DRAGON,)}


def wave_special(n: int, difficulty: float = 1.0, bosses: dict[int, tuple[int, ...]] | None = None,
                 mobs: bool = False) -> list[int]:
    """Monstres SPÉCIAUX de la vague n (après ceux de wave_plan, qui ne change pas) : les boss d'abord (`bosses` =
    tirage de la partie, sinon BOSS_WAVES), puis chamans (soignent), cracheurs (tirent de loin), trolls (coup de zone),
    loups et araignées (BEAST_SHARE de la taille de base de la vague), dont le nombre croît avec la vague. Premières
    vagues : SPECIAL_FIRST."""
    out = list((BOSS_WAVES if bosses is None else bosses).get(n, ()))
    difficulty *= _late(n)
    moon, n = n, min(n, el.TOP)                             # (la nuit, elle, dépend du vrai numéro)
    base = WAVE_BASE + WAVE_GROWTH * (n - 1)
    counts = {SHAMAN: 1 + (n - 3) // 3, SPITTER: 2 + n, TROLL: (n - 4) // 2,
              WARG: BEAST_SHARE[WARG] * base, SPIDER: BEAST_SHARE[SPIDER] * base}
    for kind, first in SPECIAL_FIRST.items():
        if n >= first:
            out += [kind] * max(0, int(round(counts[kind] * difficulty)))
    for kind, k in (mb.counts(moon, difficulty) if mobs else {}).items():
        out += [kind] * k
    return out


def _reserve_post(owner: int, i: int, kind: int, m: MapDef = CLASSIC) -> tuple:
    """Poste de la i-e réserve d'un commandant : entre sa ligne de tir et sa ligne de mêlée, dans son secteur (même
    déformation de l'arc que la ligne de départ). (x, y, orientation, largeur, type, rang POST_*)."""
    ang = m.angle((owner + (i + 0.5) / AI_RESERVE_N) / OWNERS)
    return (*m.at(ang, RESERVE_R, 1.6), m.face(ang), FILES, kind, POST_RESERVE)


@lru_cache(maxsize=64)
def _plateau_posts(shooter: int, melee: int, m: MapDef, reach: float) -> tuple[tuple[tuple, ...], ...]:
    """Garnison IA du plateau le plus utile du secteur de chaque commandant : (poste des tireurs, poste de mêlée en haut
    de la rampe la plus proche du QG), ou (). Utile = la plus grande longueur de route de la horde à portée d'un tireur
    posté en haut ; route = chemins tracés, puis tout droit jusqu'au QG (aussi depuis une arrivée sans chemin). Gardé en
    mémoire : ne dépend que de la carte et des types, alors que le monde est refait à chaque partie."""
    bx, by = m.base
    far = reach * HIGH_REACH
    lines = [*m.paths, *(((pts[-1], (bx, by)), width) for pts, width in m.paths),
             *((((sx, sy), (bx, by)), 640.0) for i, (sx, sy, *_) in enumerate(m.spawns) if not m.path_starts(i))]
    road = [np.zeros((0, 2))]                                 # la route sur toute sa largeur : 5 files de points
    for pts, width in lines:
        w = np.linspace(-PATH_LANE, PATH_LANE, 5) * width
        for (ax, ay), (cx, cy) in zip(pts, pts[1:], strict=False):
            d = math.hypot(cx - ax, cy - ay) or 1.0            # deux points confondus : pas de division par zéro
            n = max(1, int(d // CELL))
            k = np.arange(n)[:, None]
            q = np.stack([ax + (cx - ax) * k / n - (cy - ay) / d * w, ay + (cy - ay) * k / n + (cx - ax) / d * w],
                         axis=2).reshape(-1, 2)
            road.append(q[np.hypot(q[:, 0] - bx, q[:, 1] - by) <= AI_HIGH_RANGE + far])   # le reste ne sert jamais
    road = np.concatenate(road)
    best, out = [AI_HIGH_MIN / CELL] * OWNERS, [()] * OWNERS
    climbs = reachable(m, points=[(p.x + p.w / 2, p.y + p.h / 2) for p in m.plateaus])
    for p, climb in zip(m.plateaus, climbs, strict=True):
        u = (math.atan2(p.y + p.h / 2 - by, p.x + p.w / 2 - bx) - m.facing) / m.arc + 0.5
        turn = 2 * math.pi / m.arc
        o = int((u - math.floor(u / turn) * turn) * OWNERS)   # secteur (même direction, un tour de plus ou de moins)
        if not climb or not p.ramps or o >= OWNERS:
            continue
        near = road[(np.abs(road[:, 0] - p.x - p.w / 2) <= p.w / 2 + far)
                    & (np.abs(road[:, 1] - p.y - p.h / 2) <= p.h / 2 + far)]
        if len(near) <= best[o]:
            continue
        for x in np.arange(p.x + AI_HIGH_EDGE, p.x + p.w - AI_HIGH_EDGE + 1, CELL):
            for y in np.arange(p.y + AI_HIGH_EDGE, p.y + p.h - AI_HIGH_EDGE + 1, CELL):
                if math.hypot(x - bx, y - by) > AI_HIGH_RANGE:
                    continue
                seen = np.hypot(near[:, 0] - x, near[:, 1] - y) <= far
                if seen.sum() <= best[o]:
                    continue
                best[o] = float(seen.sum())
                tx, ty = near[seen].mean(axis=0)
                side, (rx, ry, rw, rh) = min(
                    zip([q[0] for q in p.ramps], p.ramp_rects(), strict=True),
                    key=lambda q: math.hypot(q[1][0] + q[1][2] / 2 - bx, q[1][1] + q[1][3] / 2 - by))
                ox, oy = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "o": (-1, 0)}[side]
                back = CLIFF / 2 + SPACING                    # premier rang juste en haut de la rampe
                files = min(int(max(rw, rh) // SPACING), max(1, int(KIND_SIZE[melee]) // 2))   # deux rangs au moins
                out[o] = ((float(x), float(y), math.atan2(ty - y, tx - x), FILES, shooter, POST_HIGH),
                          (rx + rw / 2 - ox * back, ry + rh / 2 - oy * back, math.atan2(oy, ox), files, melee,
                           POST_HIGH))
    return tuple(out)


def _guard_post(owner: int, i: int, kind: int, m: MapDef = CLASSIC) -> tuple:
    """i-e poste de la garde du QG d'un commandant : demi-cercle derrière le QG (ouest), face à la horde (est).
    Un poste de la LIGNE (POST_LINE) : un régiment de garde perdu est remplacé en priorité."""
    if m.full:                                       # QG encerclé : pas de « derrière », la garde reste chez lui
        ang = m.angle((owner + (i + 0.5) / AI_GUARDS) / OWNERS)
        return (m.base[0] + GUARD_R * math.cos(ang), m.base[1] + GUARD_R * math.sin(ang), ang, MUSTER_FILES, kind,
                POST_LINE)
    g = owner * AI_GUARDS + i
    ang = m.facing + math.pi / 2 + (g + 0.5) / (OWNERS * AI_GUARDS) * math.pi
    return (m.base[0] + GUARD_R * math.cos(ang), m.base[1] + GUARD_R * math.sin(ang), m.facing, MUSTER_FILES, kind,
            POST_LINE)


def _muster(owner: int, slot: int, m: MapDef = CLASSIC) -> tuple[float, float, float]:
    """Emplacement de la place d'armes où se rassemble le régiment sortant de la caserne (owner, emplacement 0-4) :
    (x, y, orientation). Au milieu du secteur du commandant, face à l'extérieur. Emplacement 4 (et plus) : la place
    des survivants qui se reforment (REFORM_R)."""
    ang = m.angle((owner + 0.5) / OWNERS)
    bx, by = m.base
    if slot >= 4:
        ox, oy = m.out(ang, 1.3)
        return bx + REFORM_R * ox, by + REFORM_R * oy, math.atan2(oy, ox)
    rad = MUSTER_R[slot // 2]
    side = MUSTER_SIDE if slot % 2 else -MUSTER_SIDE
    ox, oy = math.cos(ang), math.sin(ang) * (1.3 if m.ellipse else 1.0)
    n = math.hypot(ox, oy)
    tx, ty = -oy / n, ox / n                                # tangente à l'anneau
    return bx + rad * ox + side * tx, by + rad * oy + side * ty, math.atan2(oy, ox)


def hero_spawn(owner: int, m: MapDef = CLASSIC) -> tuple[float, float, float]:
    """Où le héros d'un commandant apparaît (et réapparaît) : près du QG, au milieu de son secteur, face à
    l'extérieur. (x, y, orientation)."""
    ox, oy = m.out(m.angle((owner + 0.5) / OWNERS), 1.3)
    return m.base[0] + HERO_SPAWN_R * ox, m.base[1] + HERO_SPAWN_R * oy, math.atan2(oy, ox)


def map_preview(m: MapDef) -> dict:
    """Pour l'éditeur de cartes : où chaque commandant se tient sur la carte `m` (ligne de départ : 2 régiments de
    tir puis 4 de mêlée, mêmes calculs qu'à la création du monde ; casernes ; héros) et les AVERTISSEMENTS (une place
    hors du terrain ou dans un obstacle, une arrivée de la horde sans chemin vers le QG, des gisements mal placés)."""
    pts = []
    for owner in range(OWNERS):
        for i in range(2):
            ang = m.angle((owner * 2 + i + 0.5) / (OWNERS * 2))
            pts.append(("ligne", owner, *m.at(ang, 620.0, 1.6), m.face(ang)))
        for i in range(4):
            ang = m.angle((owner * 4 + i + 0.5) / (OWNERS * 4))
            pts.append(("ligne", owner, *m.at(ang, 880.0, 1.6), m.face(ang)))
        pts.append(("heros", owner, *hero_spawn(owner, m)))
    pts += [("caserne", o, x, y, 0.0) for x, y, o, _ in _barracks(m)]
    names = OWNER_NAMES
    warn = []
    for kind, owner, x, y, _ in pts:
        bad = not (40 <= x <= m.w - 40 and 40 <= y <= m.h - 40) or any(
            ox <= x < ox + ow and oy <= y < oy + oh for ox, oy, ow, oh in m.walls)
        msg = f"commandant {names[owner]} : une place ({kind}) est hors du terrain ou dans un obstacle"
        if bad and msg not in warn:
            warn.append(msg)
    warn += [f"arrivée {i} : aucun chemin à pied jusqu'au QG" for i, ok in enumerate(reachable(m)) if not ok]
    warn += path_warnings(m) + plateau_warnings(m)
    # Gisements : distance à pied jusqu'au QG, comme dans la partie (World._ore_loads)
    blocked = np.zeros((m.w // CELL, m.h // CELL), dtype=bool)
    for ox, oy, ow, oh in m.walls:
        blocked[ox // CELL:(ox + ow) // CELL, oy // CELL:(oy + oh) // CELL] = True
    dist = _flow_field(_nav_cost(blocked), _base_sources(*m.base, blocked.shape))[0]
    cells = [float(dist[min(int(x // CELL), blocked.shape[0] - 1), min(int(y // CELL), blocked.shape[1] - 1)])
             for x, y, _ in m.deposits]
    warn += ore_warnings(m, [max(0.0, (c / 2 + 2.5) * CELL - BASE_R - ORE_RING) if c < 1e8 else math.inf
                             for c in cells], ORE_RING, CELL)
    return {"places": [{"kind": k, "owner": o, "x": round(x), "y": round(y), "face": round(f, 3)}
                       for k, o, x, y, f in pts], "warnings": warn}


def map_view(m: MapDef) -> dict:
    """De quoi dessiner une carte en petit au menu (mêmes champs que `hello`), avec les arrivées de la horde et la place
    de chaque commandant autour du QG."""
    return {"w": m.w, "h": m.h, "base": [*m.base, BASE_R], "obstacles": [list(r) for r in m.obstacles],
            "plateaus": [p.info() for p in m.plateaus], "deposits": [[round(x), round(y), g] for x, y, g in m.deposits],
            "paths": [{"points": [[round(x), round(y)] for x, y in pts], "width": wd} for pts, wd in m.paths],
            "spawns": [[round(s[0]), round(s[1])] for s in m.spawns],
            "arcs": [[round(m.angle((o + i) / OWNERS), 3) for i in (0, 1)] for o in range(OWNERS)],     # leur secteur
            "seats": [[round(v) for v in m.at(m.angle((o + 0.5) / OWNERS), 880.0, 1.6)] for o in range(OWNERS)]}


def hero_respawn_delay(wave: int) -> float:
    """Délai de réapparition d'un héros mort pendant la vague `wave` : 15 s à la vague 1 (0 = la pause qui la
    précède compte comme la vague 1), 60 s à la vague 20 (et au-delà)."""
    w = min(max(wave, 1), 20)
    return HERO_RESPAWN_MIN + (w - 1) * (HERO_RESPAWN_MAX - HERO_RESPAWN_MIN) / 19


class World:
    def __init__(self, settings: Settings | None = None) -> None:
        self.s = settings or Settings()
        self.ks = tuned_stats(self.s.monster_hp, self.s.monster_dps, self.s.monster_speed, self.s.troop_speed)
        self.map = CLASSIC if self.s.map == CLASSIC.id else load_map(self.s.map)   # ValueError si inconnue
        self.bx, self.by = self.map.base
        # Taille du terrain et des grilles (propres à la carte)
        self.w, self.h = self.map.size
        self.cols, self.rows = self.w // CELL, self.h // CELL
        self.dcols, self.drows = self.w // DCELL, self.h // DCELL
        self.ocols, self.orows = self.w // OCELL, self.h // OCELL
        self.disc_flat = _disc_flat(self.orows)
        self._dens = np.zeros((self.dcols + 2) * (self.drows + 2))   # densité de foule (voir step, 5.)
        self._dens_m = np.zeros_like(self._dens)                     # … des monstres seuls
        self.pos_scale = min(POS_SCALE, 65535 // max(self.w, self.h))
        self.rng = np.random.default_rng(self.s.seed)
        self.tick = 0
        self.day_t = 0.0                # heure (content/daytime.py) : 0 aube, 0,25 midi, 0,5 crépuscule, 0,75 minuit
        self.day_wave = 0               # vague suivie par l'horloge : effectif de départ et part éliminée
        self.day_total = 1
        self.day_p = 0.0
        self.leaks = 0                  # monstres arrivés au QG
        self.leak_kinds = np.zeros(NK, dtype=np.int64)   # … par type (diagnostic : tools/diag.py)
        self.sim_ms = 0.0               # moyenne glissante du temps de calcul d'un pas
        self.kills = 0
        self.journals: list[dict] = getattr(self, "journals", [])    # parties finies, à écrire sur disque (main.py)
        self.endless = False                 # partie déjà gagnée, continuée au-delà de la dernière vague (endless.py)
        self.grown = (1.0, 1.0)              # x PV et x dégâts des monstres, déjà comptés dans self.ks
        self.told: dict[int, int] = {}       # monstres tués déjà inscrits au profil, par commandant
        self.long_pause = 0.0                # la première pause d'une partie continuée est plus longue
        self.result: dict | None = None      # bilan de la partie qui vient de finir (lu une fois par main.py)
        # Partie : phase, vague en cours, temps restant de la pause, quota de la vague, PV du QG, bilan
        self.phase = PHASE_LOBBY if self.s.lobby else PHASE_PAUSE
        self.wave = 0
        self.timer = 0.0 if self.s.lobby else FIRST_PAUSE
        self.pause_total = FIRST_PAUSE       # durée de la pause en cours (horloge du jour)
        self.empty_t = 0.0               # temps sans aucun joueur assis, pendant une partie
        self.wave_left = 0               # monstres de la vague encore à lâcher
        self.wave_tail = 0.0             # temps écoulé depuis le dernier monstre lâché de la vague
        self.wave_queue: list[tuple[int, int]] = []   # spéciaux pas encore lâchés (boss en tête) : (type, arrivée)
        # Composition de la vague PAR ARRIVÉE, tirée pendant la pause (annonce exacte), puis lâchée telle quelle
        self.next_base = self.wave_base = np.zeros((len(self.map.spawns), 4), dtype=np.int64)   # [arrivée, type - RAT]
        self.next_queue: list[tuple[int, int]] = []
        self.roster_wave = 0              # numéro de la vague tirée
        self.focus = -1                   # arrivée principale de la vague en cours (-1 = aucune : horde sans fin)
        self.next_focus = -1              # … et celle de la prochaine vague, annoncée pendant la pause
        self.focus_rng = np.random.default_rng(self.s.seed + 7919)   # tirages à part : le reste ne change pas
        self.boss_waves = draw_bosses(np.random.default_rng(self.s.seed + 5557)) if BOSS_DRAW else dict(BOSS_WAVES)
        self.boss_rng = np.random.default_rng(self.s.seed + 6607)    # boss d'une partie continuée
        self.base_hp = self.base_hp_max = BASE_HP
        self.regs_lost = 0
        self.games = getattr(self, "games", 0)

        self.blocked = np.zeros((self.cols, self.rows), dtype=bool)
        for ox, oy, ow, oh in self.map.obstacles:
            self.blocked[ox // CELL:(ox + ow) // CELL, oy // CELL:(oy + oh) // CELL] = True
        # Plateaux : falaises (murs, comme les obstacles), rampes, et cases du haut (avantage des tireurs)
        self.cliff = np.zeros_like(self.blocked)
        self.ramp = np.zeros_like(self.blocked)
        self.high = np.zeros_like(self.blocked)
        for p in self.map.plateaus:
            for grid, rects in ((self.cliff, p.cliffs()), (self.ramp, p.ramp_rects()), (self.high, [p.top])):
                for ox, oy, ow, oh in rects:
                    grid[ox // CELL:(ox + ow) // CELL, oy // CELL:(oy + oh) // CELL] = True
        self.has_high = bool(self.map.plateaus)
        self.blocked |= self.cliff
        self.cost = _nav_cost(self.blocked)
        # Carte « vers le QG » (fixe) : suivie par les soldats en déroute. La carte de la horde (fdx, fdy) vise le QG
        # ET les soldats en ligne ; elle est recalculée toutes les FLOW_EVERY ticks.
        dist, self.bdx, self.bdy = _flow_field(self.cost, _base_sources(self.bx, self.by, (self.cols, self.rows)))
        # Cases où la horde à pied ne va jamais : obstacles et poches fermées derrière eux (un héros volant s'y fatigue)
        self.qg_dist = dist
        self.perch = self.blocked | (dist == np.iinfo(np.int32).max)
        self.fdx, self.fdy = self.bdx.copy(), self.bdy.copy()
        self.flow_ms = 0.0
        # Chemins de la horde tracés à la main : tous les segments à la suite, une ligne par segment
        # (départ x, y, direction ux, uy, longueur, normale nx, ny, dernier du chemin ?, largeur du couloir)
        self.paths_mode = bool(self.map.paths)
        segs, self.path_first = [], []
        for pts, width in self.map.paths:
            self.path_first.append(len(segs))
            for k, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:], strict=False)):
                ln = math.hypot(bx - ax, by - ay)
                ux, uy = (bx - ax) / ln, (by - ay) / ln
                segs.append((ax, ay, ux, uy, ln, -uy, ux, float(k == len(pts) - 2), width))
        self.segs = np.array(segs, dtype=np.float64).reshape(-1, 9)
        self.spawn_paths = [self.map.path_starts(i) for i in range(len(self.map.spawns))]

        self.x = np.zeros(CAP)
        self.y = np.zeros(CAP)
        self.vx = np.zeros(CAP)
        self.vy = np.zeros(CAP)
        self.hp = np.zeros(CAP)
        self.alive = np.zeros(CAP, dtype=bool)
        self.team = np.zeros(CAP, dtype=np.int8)       # 0 soldat, 1 monstre, 2 ouvrier, 3 vampire, 4 ver
        self.kind = np.zeros(CAP, dtype=np.int64)
        self.reg = np.full(CAP, -1, dtype=np.int64)
        # Ouvriers (content/workers.py) : commandant (-1 = pas un ouvrier), tâche, gisement où il retourne (-1 = aucun),
        # chantier en cours, durée de la tâche, or porté, but et distance d'arrivée, point de passage visé,
        # meilleure approche de ce point et temps passé sans s'en approcher
        self.w_owner = np.full(CAP, -1, dtype=np.int64)
        self.w_task = np.zeros(CAP, dtype=np.int64)
        self.w_dep = np.full(CAP, -1, dtype=np.int64)
        self.w_job = np.full(CAP, -1, dtype=np.int64)
        self.w_t = np.zeros(CAP)
        self.w_cargo = np.zeros(CAP)
        self.w_gx, self.w_gy, self.w_ar = np.zeros(CAP), np.zeros(CAP), np.zeros(CAP)
        self.w_nx, self.w_ny = np.zeros(CAP), np.zeros(CAP)
        self.w_best, self.w_wait = np.zeros(CAP), np.zeros(CAP)
        self.w_tries = np.zeros(CAP, dtype=np.int64)
        self.w_path: dict[int, list[tuple[float, float]]] = {}   # points de passage restants (après celui visé)
        self.w_jobs: dict[int, list[int]] = {}                   # chantiers promis à cet ouvrier (dont celui en cours)
        self.w_then: dict[int, tuple[float, float]] = {}         # où aller après le dernier chantier (Maj + clic droit)
        self.train_n = np.zeros(OWNERS, dtype=np.int64)          # ouvriers en formation au QG (payés)
        self.train_t = np.zeros(OWNERS)                          # s écoulées pour le premier de la file
        self.ore_gold = np.zeros(OWNERS)                         # or rapporté par ses ouvriers (bilan, tools.diag)
        # Vampires de Dracula (équipe VAMPIRE) : commandant, s restantes, monstre visé ; naissances du pas en cours
        self.v_owner = np.zeros(CAP, dtype=np.int64)
        self.v_t = np.zeros(CAP)
        self.v_goal = np.full(CAP, -1, dtype=np.int64)
        self.v_born: list[tuple] = []
        self.vamp_rng = np.random.default_rng(self.s.seed + 104729)   # tirages à part : le reste ne change pas
        self.slot = np.zeros(CAP, dtype=np.int64)
        self.anim = np.zeros(CAP, dtype=np.uint8)
        self.face = np.zeros(CAP)                      # angle en radians
        # Statistiques des héros (étape H3) dans le chemin vectorisé : multiplicateurs PAR UNITÉ, à 1 pour tout le
        # monde sauf les héros (recopiés depuis leurs stats résolues par _apply_hero_stats, remis à 1 par _spawn)
        self.u_atk = np.ones(CAP)                      # x dps du type
        self.u_taken = np.ones(CAP)                    # x dégâts reçus : 100 / (100 + armure)
        self.u_speed = np.ones(CAP)                    # x vitesse du type
        # Héros volant (Drake) : u_fly = passe au-dessus du terrain et des troupes ; u_air = en plein vol (hors
        # d'atteinte, ne frappe pas) ; u_mute = ne frappe pas (sort en cours) ; u_reach = allonge si plus longue
        self.u_fly = np.zeros(CAP, dtype=bool)
        self.u_air = np.zeros(CAP, dtype=bool)
        self.u_mute = np.zeros(CAP, dtype=bool)
        self.u_safe = np.zeros(CAP, dtype=bool)        # invulnérable (toujours visé et frappé)
        self.u_reach = np.zeros(CAP)
        self.u_leech = np.zeros(CAP)                   # vol de vie d'un héros : part des dégâts de ses coups
        # Altérations d'état posées par les sorts : ralenti (x vitesse ET x dégâts), brûlure (dps, lanceur), projection
        self.slow = np.ones(CAP)
        self.slow_t = np.zeros(CAP)
        self.slow_m = np.ones(CAP)                          # ralenti seul ; `slow` = 0 tant que l'unité est gelée
        self.ice_t = np.zeros(CAP)
        self.vuln_t = np.zeros(CAP)                    # s de vulnérabilité (monstre : u_taken > 1 pendant ce temps)
        self.mark_t = np.zeros(CAP)                    # s de marque des elfes (content/factions/elfes.py)
        self.burn_dps = np.zeros(CAP)
        self.burn_t = np.zeros(CAP)
        self.burn_by = np.zeros(CAP, dtype=np.int64)
        self.kb_t = np.zeros(CAP)
        self.kb_vx = np.zeros(CAP)
        self.kb_vy = np.zeros(CAP)
        # Sorts des héros (étape H4) : dégâts à appliquer au prochain pas et commandant qui les a lancés (or, XP)
        self.spell_dmg = np.zeros(CAP)
        self.spell_by = np.full(CAP, -1, dtype=np.int64)
        # Pour le tableau des scores (content/scores.py) : qui est derrière ces dégâts (tours à part)
        self.spell_src = np.full(CAP, -1, dtype=np.int64)    # commandant x N_SRC + source
        self.hit_src = HERO                                  # source des dégâts en cours (compétence : le régiment)
        self._tower_hits: tuple | None = None                # tirs des tours de ce pas (monstres, commandants, dégâts)
        self._bites = (np.zeros(0, np.int64),) * 3           # morsures des vampires de ce pas (idem)
        self.taunt_t = np.zeros(CAP)                   # provocation (Paladin) : s restantes, et par quel héros
        self.taunt_by = np.full(CAP, -1, dtype=np.int64)
        self._occ = np.zeros((self.ocols + 2 * _BR) * (self.orows + 2 * _BR), dtype=bool)     # grille du pas d'avant
        self.light_walls: list[dict] = []              # murs de lumière (heroes/paladin.py)
        self.loot_zones: list[dict] = []               # zones de butin (heroes/taiko.py)
        self.loot = np.ones(CAP)                       # or des monstres tués à ce pas x (zones de butin)
        self.pending: list[tuple[float, int, SpellDef, float, float, int]] = []   # effets retardés (t, lanceur…)
        self.wobble = self.rng.uniform(-1, 1, CAP)     # écart propre à chacun pendant une déroute
        self.m_seg = np.full(CAP, -1, dtype=np.int64)  # monstre : segment de chemin suivi (-1 = aucun)
        self.m_high = np.zeros(CAP, dtype=bool)        # monstre en colère contre un tireur posté sur un PLATEAU
        self.m_angry = np.zeros(CAP)                   # monstre : poursuit les tireurs jusqu'à ce pas (tick)
        self.chase: list[tuple | None] = [None, None]  # cartes de poursuite : tireurs en hauteur, tous (_chase_map)
        self.m_lane = np.zeros(CAP)                    # monstre : écart latéral dans le couloir (part de la largeur)
        # Réseau : ce que les clients connaissent déjà (pour n'envoyer que les différences)
        self.spawned = np.zeros(CAP, dtype=bool)       # (ré)apparus depuis le dernier snapshot
        self.prev_alive = np.zeros(CAP, dtype=bool)
        self.shot_t = np.zeros(CAP)                    # temps écoulé depuis le dernier tir visible
        self._shots: list[np.ndarray] = []             # tirs depuis le dernier snapshot (lignes id, x, y)
        self.known_x = np.zeros(CAP, dtype=np.int64)
        self.known_y = np.zeros(CAP, dtype=np.int64)

        n_reg = MAX_REGS
        self.reg_state = np.full(n_reg, REG_EMPTY, dtype=np.int64)
        self.reg_morale = np.full(n_reg, 100.0)
        self.reg_kind = np.zeros(n_reg, dtype=np.int64)
        self.reg_owner = np.zeros(n_reg, dtype=np.int64)
        self.reg_cx = np.zeros(n_reg)
        self.reg_cy = np.zeros(n_reg)
        self.reg_face = np.zeros(n_reg)
        self.reg_pool = np.zeros(n_reg, dtype=np.int64)   # survivants revenus au QG, prêts à se reformer
        self.reg_timer = np.zeros(n_reg)
        self.reg_interval = np.full(n_reg, REG_TIME / REG_SIZE)   # intervalle entre deux soldats qui rejoignent
        self.reg_mixed = np.zeros(n_reg, dtype=bool)         # plusieurs types de soldats (reg_kind = le majoritaire)
        self.reg_core = np.zeros(n_reg, dtype=bool)          # mixte formé avec >= MIXED_CORE du majoritaire
        self.reg_xp = np.zeros(n_reg)                        # expérience (content/veterans.py)
        self.reg_lvl = np.ones(n_reg, dtype=np.int64)        # niveau, 1 à 5
        self.reg_met = np.zeros(n_reg, dtype=bool)           # a vu l'ennemi de près pendant cette vague
        self.reg_free = np.zeros(n_reg, dtype=bool)          # reg_todo = des survivants du dépôt (gratuits)
        self.reg_speed = self.ks[np.zeros(n_reg, dtype=np.int64), SPEED].copy()   # pas du plus lent
        self.reg_turn = np.full(n_reg, TURN_RATE)
        self.reg_max_morale = np.full(n_reg, 100.0)
        self.reg_cd = np.zeros((n_reg, 4))               # recharge restante des 4 compétences de troupe (s)
        self.reg_buff = np.zeros(n_reg)                  # s restantes de l'effet temporaire en cours
        self.reg_mul = np.ones((n_reg, 3))               # (attaque, dégâts reçus, vitesse) de l'effet en cours
        self.reg_healer = np.zeros((n_reg, 2), dtype=np.int64)   # … commandant et type du soigneur (scores)
        self.reg_regen = np.zeros(n_reg)                 # régénération (cri de ralliement) : part des PV max par s
        self.reg_regen_t = np.zeros(n_reg)               # … et s restantes
        self._mul_dirty = False
        self.reg_cap = np.full(n_reg, REG_SIZE, dtype=np.int64)   # effectif d'un régiment complet (selon son type)
        self.reg_alive = np.zeros(n_reg, dtype=np.int64)
        self.reg_files = np.full(n_reg, FILES, dtype=np.int64)   # largeur de la ligne (soldats par rang)
        # Objectif donné par le commandant : position du centre du 1er rang, orientation, largeur
        self.reg_tx = np.zeros(n_reg)
        self.reg_ty = np.zeros(n_reg)
        self.reg_tface = np.zeros(n_reg)
        self.reg_tfiles = np.full(n_reg, FILES, dtype=np.int64)
        self.reg_form = np.full(n_reg, LINE, dtype=np.int64)   # formation (content/formations.py)
        self.reg_moving = np.zeros(n_reg, dtype=bool)
        self.reg_path: list[list[tuple[float, float]]] = [[] for _ in range(n_reg)]   # points de passage
        self.reg_wait = np.zeros(n_reg)                      # temps passé sans se rapprocher de son but
        self.reg_best = np.full(n_reg, np.inf)               # plus courte distance au but atteinte (progrès)
        self.reg_lag = np.zeros(n_reg, dtype=bool)           # trop de soldats de l'autre côté d'une falaise : ralentit
        self.reg_shut = np.zeros(n_reg, dtype=bool)          # murailles : aucun passage ouvert, il attend
        self.reg_climb = np.zeros(n_reg, dtype=bool)         # ... régiment IA : il passe par des échelles
        self.reg_guide: dict[int, tuple] = {}                # régiment -> carte de flux vers son centre (traînards)
        self.reg_ghost = np.zeros(n_reg, dtype=bool)         # coincé : passe à travers (les soldats s'écartent)
        self.reg_pass = np.zeros(n_reg, dtype=bool)          # traverse la mêlée sans s'arrêter (charge fantôme)
        self.reg_side = np.zeros(n_reg)                      # côté choisi pour contourner (+1 / -1, 0 = aucun)
        # IA : poste de chaque régiment (objectif à reprendre) et régiment débandé dont il bouche la brèche (-1)
        self.reg_cover = np.full(n_reg, -1, dtype=np.int64)
        self.reg_loss = np.zeros((n_reg, len(CAUSES)))     # moral perdu récemment, par cause (raison des déroutes)
        self.reg_run = np.zeros(n_reg)                      # temps de marche (charge)
        self.reg_idle = np.zeros(n_reg)                     # temps depuis l'arrêt
        self.reg_charge = np.zeros(n_reg)                   # temps de charge restant
        self.reg_steady = np.zeros(n_reg)                   # s pendant lesquelles il ne peut pas se débander
        self.reg_waver = np.zeros(n_reg)                    # s avant la débandade (> 0 : chancelant)
        self.reg_saved = np.zeros(n_reg)                    # s pendant lesquelles il ne peut plus chanceler
        self.waver_saves = np.zeros((OWNERS, 3), dtype=np.int64)   # sauvetages par commandant : héros, moral, relève
        self.aids: dict[tuple[int, str], list[float]] = {}  # effets reçus d'un autre régiment (aid_reg)
        self.turned = np.zeros(CAP, dtype=bool)             # unités qui viennent de changer de camp (à renvoyer)
        self.reg_kite_t = np.full(n_reg, np.inf)            # steppes : s depuis le dernier recul ou harcèlement
        self.reg_gauge = np.zeros(n_reg)                    # jauge de faction (content/gauges.py)
        self.reg_cran = np.zeros(n_reg, dtype=np.int64)     # ... et cran atteint (0 à 3, _update_factions)
        for f in F_FACTORS:                                 # facteurs du pas, par régiment (règles de faction) : f_atk…
            setattr(self, "f_" + f, np.ones(n_reg))
        self._f_on = False                                  # un facteur au moins n'est pas à 1
        self.ai_lead = np.zeros(n_reg, dtype=bool)          # IA : mené par sa règle de faction (ni brèche, ni retour)
        self.rules = {c.id: c(self) for c in FACTION_RULES}
        self.reg_gap = np.full(n_reg, SPACING)              # px entre deux soldats (canons : plus écartés)
        self.reg_away = np.zeros(n_reg, dtype=bool)         # envoyé ailleurs par sa règle de faction (ravitaillement) :
        #                                                     l'IA ne le compte pas et ne le rappelle pas à son poste
        self.reg_hold = np.zeros(n_reg, dtype=bool)         # « tenir position » : ne recule pas (tir parthe)
        # File d'ordres (Maj + clic droit) : objectifs suivants (x, y, face, largeur), pris à l'arrivée du précédent
        self.reg_queue: list[list[tuple[float, float, float, int]]] = [[] for _ in range(n_reg)]
        self.events: list[dict] = []                        # déroutes récentes (à diffuser aux clients)
        self.reg_reserve = np.zeros(n_reg, dtype=np.int8)     # rang du poste d'un régiment IA (POST_*)
        self.reg_want = np.full(n_reg, -1, dtype=np.int64)    # type VOULU à son poste (-1 = le sien)
        # Héros (étape H2) : place de régiment de chaque commandant, temps avant sa réapparition, repli de l'IA
        self.reg_hero = np.zeros(n_reg, dtype=bool)          # cette place est celle d'un héros
        self.reg_fly = np.zeros(n_reg, dtype=bool)           # … d'un héros volant (marche en ligne droite)
        self.reg_lock = np.zeros(n_reg, dtype=bool)          # héros pas contrôlable : ses ordres attendent
        self.hero_reg = HERO_REGS + np.arange(OWNERS)
        self.hero_respawn = np.zeros(OWNERS)                 # s avant la réapparition (héros mort)
        self.hero_flee = np.zeros(OWNERS, dtype=bool)        # héros IA rentré se soigner au QG
        # Étape H3 : niveau, XP, points de talent, statistiques (objets Python, neufs à chaque partie)
        # Héros choisi de chaque commandant (étape H6) : gardé d'une partie à l'autre, comme la faction
        self.hero_pick = list(self.hero_pick) if hasattr(self, "hero_pick") else [DEFAULT_HERO] * OWNERS
        self.heroes = [Hero(o, HEROES[self.hero_pick[o]]) for o in range(OWNERS)]
        self.nests = nst.Nests(self)
        self.raiders = rd.Raiders(self)                     # sapeurs, rôdeurs, balistes
        self.dark = dk.Dark(self)                           # spectres, chevaliers noirs
        self.mobs = mb.Mobs(self)                           # porte-pavois, sangliers, trolls des marais
        self.champions = chp.Champions(self)                 # mini-boss : monstres couronnés d'un pouvoir
        self.support = aih.Support(self)                     # entraide des IA : régiments prêtés à un autre secteur
        self.worms = sw.Worms(self)                          # vers des sables : sous terre, dehors
        self.dragons = dr.Dragons(self)                      # Dragons de cendre : vol, traînées, sol en feu
        self.liches = li.Liches(self)                        # Rois-liches : reliquaires, morts relevés
        self.fx_out: list[dict] = []                         # effets visuels créés par les mécaniques (à diffuser)
        self.aoes: list[dict] = []                           # attaques de zone de boss annoncées, pas encore tombées
        self.aoe_dmg = np.zeros(CAP)                         # dégâts de ces attaques, appliqués au pas où elles tombent
        self.aoe_hit = False
        self.aoe_id = 0                                      # n° de la dernière attaque annoncée
        self.boss_cd: dict[int, float] = {}                  # unité de boss -> s avant sa prochaine attaque
        self.boss_hold: dict[int, float] = {}                # boss immobilisé par son attaque -> s restantes
        self.boss_dash: dict[int, list] = {}                 # boss -> [cos, sin, px restants] d'une ruée en cours
        self.boss_n: dict[int, int] = {}                     # unité de boss -> nombre d'attaques lancées (rotation)
        self.private_out: list[tuple[int, dict]] = []        # messages pour UN commandant (notices, demandes)
        self.prompts: dict[int, dict] = {}                   # demandes en attente d'une réponse (duel de dés…)
        self.prompt_seq = 0
        # Grille de marche des régiments : obstacles élargis (le centre d'un bloc passe loin des rochers)
        self.march_cost = np.where(_dilate(self.blocked, PATH_MARGIN), 0, 1).astype(np.int8)
        self.plain_cost = np.where(self.blocked, 0, 1).astype(np.int8)
        self.humans: dict[int, str] = {}                     # commandant -> nom du joueur qui le tient
        # Économie : or, file de recrutement de chaque caserne (bâtiment -> types), dépôt de survivants (par type),
        # postes laissés vacants (IA)
        self.gold = np.full(OWNERS, START_GOLD)
        self.gold_earned = np.zeros(OWNERS)
        self.scores = sc.Scores(self, OWNERS)                # tableau des scores et journal de la partie
        self.b_queue: dict[int, list[int]] = {}
        self.depot = np.zeros((OWNERS, NK), dtype=np.int64)
        # Postes vacants d'un commandant IA : (x, y, orientation, largeur, type, rang POST_*). Au départ, ses postes de
        # réserve, qu'il achète dès qu'il a l'or ; un poste de la ligne passe toujours avant un poste de réserve.
        # Faction de chaque commandant : gardée d'une partie à l'autre (restart), sinon celle des réglages
        self.faction = list(self.faction) if hasattr(self, "faction") else list(self.s.factions)
        self.vacant: list[list[tuple]] = [[_reserve_post(o, i, FACTIONS[self.faction[o]]["reserve"][i], self.map)
                                           for i in range(AI_RESERVE_N)] for o in range(OWNERS)]
        self.high_posts = [self._high_posts(o) for o in range(OWNERS)]   # garnison de plateau de chaque IA
        for o, posts in enumerate(self.high_posts):          # ... à la place de sa réserve
            if posts:
                self.vacant[o] = list(posts)
        self.high_lost = np.full(OWNERS, -1)                 # vague où elle a été perdue
        self.guards = np.zeros(OWNERS, dtype=np.int64)       # postes de garde du QG déjà créés par chaque IA
        self.b_reg = np.full(MAX_BUILDINGS, -1, dtype=np.int64)   # régiment en train de sortir de chaque caserne
        self.forming = np.full(OWNERS, -1, dtype=np.int64)  # régiment de survivants en train de se reformer
        self.reg_todo: list[list[int]] = [[] for _ in range(n_reg)]   # recrues encore à faire sortir (types)
        self.reg_door = np.zeros((n_reg, 2))                 # d'où sortent ses recrues
        self.barracks = _barracks(self.map)                  # emplacements par défaut des casernes (départ, IA)
        # Bâtiments (étape C1, content/buildings.py) : type (-1 = place libre), commandant ; caserne : modèle
        # (content/halls.py), niveau (1 à 3) et amélioration en cours (s écoulées, -1 = aucune) ; position, PV,
        # avancement du chantier (0 à 1 ; 1 = terminé), chantier arrêté faute d'or
        self.b_type = np.full(MAX_BUILDINGS, -1, dtype=np.int64)
        self.b_owner = np.full(MAX_BUILDINGS, -1, dtype=np.int64)
        self.b_hall = np.full(MAX_BUILDINGS, -1, dtype=np.int64)
        self.b_tier = np.zeros(MAX_BUILDINGS, dtype=np.int64)
        self.b_up = np.full(MAX_BUILDINGS, -1.0)
        self.b_x = np.zeros(MAX_BUILDINGS)
        self.b_y = np.zeros(MAX_BUILDINGS)
        self.b_hp = np.zeros(MAX_BUILDINGS)
        self.b_prog = np.zeros(MAX_BUILDINGS)
        self.b_stall = np.zeros(MAX_BUILDINGS, dtype=np.int64)   # chantier : 0 avance, 1 faute d'or, 2 sans ouvrier
        self.b_shot_t = np.zeros(MAX_BUILDINGS)              # tours : temps depuis le dernier tir
        self.b_life = np.full(MAX_BUILDINGS, np.inf)         # barricades : s avant de s'effondrer
        self.b_ang = np.zeros(MAX_BUILDINGS)                 # palissades : orientation du tronçon (rad)
        self.b_version = 0                                   # change à chaque bâtiment posé / détruit / terminé
        self._bld_grid_v = -1                                # (grille des bâtiments frappés, refaite à chaque version)
        self._wall_v = -1                                    # (mur des palissades et coût de flux, idem)
        self.base_cost = self.chase_cost = self.cost
        # Recherches (étape C4) : faites, en cours (-1 = aucune), avancement (0 à 1), arrêt (0 avance, 1 faute d'or,
        # 2 sans atelier terminé) ; tables d'effets refaites à chaque recherche finie (_research_tables)
        self.res_done = np.zeros((OWNERS, len(RESEARCH)), dtype=bool)
        self.res_cur = np.full(OWNERS, -1, dtype=np.int64)
        self.res_prog = np.zeros(OWNERS)
        self.res_stall = np.zeros(OWNERS, dtype=np.int64)
        self.reg_cost = REG_COST.astype(np.float64)          # prix d'un régiment par type (augmentation « ligne »)
        self.aug = ag.Draft(self)
        self.forge = fg.Forge(self)                         # améliorations sans fin du mode « Continuer »
        self.relics = rl.Relics(self)
        self.ramparts = rmp.Ramparts(self)                   # murailles et portes
        self._research_tables()
        self.wall_occ = np.zeros((self.ocols + 2 * _BR) * (self.orows + 2 * _BR), dtype=bool)
        for o in range(OWNERS if self.s.prebuilt else 0):    # ses casernes, terminées et au niveau maximal
            for i, h in enumerate(FACTIONS[self.faction[o]]["halls"]):
                x, y, _, _ = self.barracks[o * HALL_SPOTS + i]
                self.b_tier[self._add_building(BARRACKS, o, x, y, h, done=True)] = len(HALL_TIERS[h])
        # Gisements d'or (communs à tous) : x, y, or/s ; distance à pied jusqu'au QG et charge d'un ouvrier
        self.dep = np.array(self.map.deposits, dtype=np.float64).reshape(-1, 3)
        self.dep_dist, self.dep_load = self._ore_loads()
        # Ligne de front en arc devant le QG (16 régiments de mêlée) ; archers et mages en seconde ligne (8).
        # Chaque commandant tient un secteur de l'arc.
        start_n = OWNERS * REGS_PER_OWNER
        melee_n = OWNERS * 4
        ranged_n = start_n - melee_n
        mi = ri = 0
        for r in range(start_n):
            owner, k = divmod(r, REGS_PER_OWNER)
            kinds = FACTIONS[self.faction[owner]]["start"]
            self.reg_state[r] = REG_LINE
            self.reg_owner[r] = owner
            self.reg_kind[r] = kinds[k]
            for rule in self.rules.values():
                rule.new_regiment(r)
            self.reg_cap[r] = KIND_SIZE[kinds[k]]
            self.reg_form[r] = KIND_FORM[kinds[k]]
            self.reg_gap[r] = SPACING * KIND_SPREAD[kinds[k]]
            self.reg_speed[r] = self.ks[kinds[k], SPEED]
            shoots = [self.ks[i, REACH] >= 60 for i in kinds]
            behind = [i for i in range(REGS_PER_OWNER) if SUPPORT[kinds[i]]]
            if behind and k not in behind:                    # la ligne se répartit sans les soutiens
                mates = [i for i in range(REGS_PER_OWNER) if i not in behind
                         and shoots[i] == shoots[k]]
                u = (owner + (mates.index(k) + 0.5) / len(mates)) / OWNERS
                rad = 620.0 if shoots[k] else 880.0
            elif behind:                                      # soutiens : juste derrière la ligne
                u = (owner + (behind.index(k) + 1) / (len(behind) + 1)) / OWNERS
                rad = SUPPORT_R
            elif shoots[k] and not (all(shoots) and k < 4):   # (que des tireurs : les 4 premiers tiennent la ligne)
                u = (owner * 2 + ri % 2 + 0.5) / ranged_n
                ri += 1
                rad = 620.0
            else:
                u = (owner * 4 + mi % 4 + 0.5) / melee_n
                mi += 1
                rad = 880.0
            ang = self.map.angle(u)                             # classique : -1,15..1,15 rad autour de l'axe est
            self.reg_cx[r], self.reg_cy[r] = self.map.at(ang, rad, 1.6)
            self.reg_face[r] = self.map.face(ang)
            self.reg_tx[r], self.reg_ty[r] = self.reg_cx[r], self.reg_cy[r]
            self.reg_tface[r] = self.reg_face[r]
            for s, man in enumerate(men_of(kinds[k])):          # (une escouade a plusieurs types de soldats)
                sx, sy = self._slot_pos(r, s)
                self._spawn(0, man, sx, sy, reg=r, slot=s)
        for owner in range(OWNERS):
            if rule := self.rules.get(self.faction[owner]):
                rule.start(owner, range(owner * REGS_PER_OWNER, (owner + 1) * REGS_PER_OWNER))
        for owner in range(OWNERS):                           # un héros par commandant, près du QG
            self._place_hero(owner)

        for owner in range(OWNERS):                           # ses ouvriers, déjà à la récolte
            for _ in range(self.s.workers):
                self._new_worker(owner)

        self._set_home(np.arange(n_reg))
        # Effectifs comptés tout de suite : au salon la simulation ne fait aucun pas, et le client n'affiche pas un
        # régiment à 0 vivant (ni emprise ni drapeau)
        sold = np.flatnonzero(self.alive & (self.team == 0))
        self.reg_alive = np.bincount(self.reg[sold], minlength=n_reg).astype(np.int64)
        self._pick_focus()                                     # côté attaqué en priorité par la vague 1

    # ------------------------------------------------------------------ outils
    def _set_home(self, regs) -> None:
        """Le poste d'un régiment IA = son objectif actuel (position, orientation, largeur)."""
        if not hasattr(self, "home_x"):
            n = len(self.reg_state)
            self.home_x, self.home_y = np.zeros(n), np.zeros(n)
            self.home_face, self.home_files = np.zeros(n), np.full(n, FILES, dtype=np.int64)
        self.home_x[regs], self.home_y[regs] = self.reg_tx[regs], self.reg_ty[regs]
        self.home_face[regs], self.home_files[regs] = self.reg_tface[regs], self.reg_tfiles[regs]

    def _new_regiment(self, owner: int, kind: int, cx: float, cy: float, face: float,
                      state: int = REG_REFORM) -> int:
        """Occupe une place libre pour un nouveau régiment (vide : ses soldats arriveront ensuite). -1 si plus de
        place, ou si le commandant est à son plafond de régiments (max_regs)."""
        used = self.reg_state != REG_EMPTY
        if self._used_regs(owner) >= self.max_regs(owner):
            return -1
        free = np.flatnonzero(~used)
        if not len(free):
            return -1
        r = int(free[0])
        self.reg_state[r] = state
        self.reg_hero[r] = False
        self.reg_owner[r], self.reg_kind[r] = owner, kind
        self.reg_cap[r] = KIND_SIZE[kind]
        self.reg_form[r] = KIND_FORM[kind]
        self.reg_cd[r], self.reg_buff[r], self.reg_mul[r] = 0.0, 0.0, 1.0
        self.reg_regen[r], self.reg_regen_t[r] = 0.0, 0.0
        self.reg_mixed[r] = self.reg_core[r] = self.reg_free[r] = self.reg_met[r] = False
        self.reg_xp[r], self.reg_lvl[r], self.aug.peak[r] = 0.0, 1, 0
        self.reg_gap[r] = SPACING * KIND_SPREAD[kind]
        self.reg_gauge[r], self.reg_cran[r], self.ai_lead[r] = 0.0, 0, False
        self.reg_steady[r] = self.reg_waver[r] = self.reg_saved[r] = 0.0
        self.aids = {k: v for k, v in self.aids.items() if k[0] != r}
        for rule in self.rules.values():
            rule.new_regiment(r)
        self.reg_speed[r] = self.ks[kind, SPEED]
        self.reg_turn[r] = TURN_RATE
        self.reg_max_morale[r] = 100.0
        self.reg_morale[r] = 100.0
        self.reg_cx[r], self.reg_cy[r], self.reg_face[r] = cx, cy, face
        self.reg_tx[r], self.reg_ty[r], self.reg_tface[r] = cx, cy, face
        self.reg_files[r] = self.reg_tfiles[r] = FILES
        self.reg_alive[r] = self.reg_pool[r] = 0
        self.reg_timer[r] = 0.0
        self.reg_moving[r] = False
        self.reg_path[r] = []
        self.reg_wait[r], self.reg_best[r], self.reg_ghost[r], self.reg_side[r] = 0.0, np.inf, False, 0.0
        self.reg_cover[r] = -1
        self.reg_reserve[r] = False
        self.reg_kite_t[r] = np.inf
        self.reg_hold[r] = self.reg_away[r] = False
        self.reg_queue[r] = []
        self._set_home([r])
        return r

    def max_regs(self, owner: int) -> int:
        """Plafond de régiments d'un commandant, héros non compris (plus haut pour les petites escouades modernes)."""
        return (FACTIONS[self.faction[owner]].get("max_regs", MAX_REGS_PER_OWNER)
                + self.aug.extra_regs(owner))

    def roster(self, owner: int) -> tuple[int, ...]:
        return FACTIONS[self.faction[owner]]["roster"]

    def bosses_ahead(self) -> bool:
        return any(self.wave < n <= self.s.waves for n in self.boss_waves)

    def _used_regs(self, owner: int) -> int:
        """Régiments d'un commandant qui comptent dans son plafond (son héros n'y compte pas)."""
        return int(((self.reg_state != REG_EMPTY) & (self.reg_owner == owner) & ~self.reg_hero).sum())

    # ------------------------------------------------------------------ héros (étape H2)
    def _place_hero(self, owner: int) -> bool:
        """(Ré)installe le héros de ce commandant près du QG, PV au maximum, sans ordre. False si plus aucune place
        d'unité libre (il réessaiera une seconde plus tard)."""
        r = int(self.hero_reg[owner])
        x, y, face = hero_spawn(owner, self.map)
        self.reg_hero[r] = True
        self.reg_owner[r], self.reg_kind[r], self.reg_mixed[r] = owner, HERO, False
        self.reg_form[r] = LINE
        if self._spawn(0, HERO, x, y, reg=r, slot=0) < 0:
            self.reg_state[r] = REG_REFORM
            self.reg_alive[r] = 0
            self.hero_respawn[owner] = 1.0
            return False
        self.reg_state[r] = REG_LINE
        self.reg_turn[r] = HERO_TURN
        self.reg_max_morale[r] = self.reg_morale[r] = 100.0
        self.reg_cx[r], self.reg_cy[r], self.reg_face[r] = x, y, face
        self.reg_tx[r], self.reg_ty[r], self.reg_tface[r] = x, y, face
        self.reg_files[r] = self.reg_tfiles[r] = 1
        self.reg_alive[r], self.reg_pool[r] = 1, 0
        self.reg_moving[r] = False
        self.reg_path[r] = []
        self.reg_hold[r] = False
        self.reg_queue[r] = []
        self.reg_wait[r], self.reg_best[r], self.reg_ghost[r], self.reg_side[r] = 0.0, np.inf, False, 0.0
        self.reg_cover[r] = -1
        self.reg_reserve[r] = False
        self.reg_todo[r] = []
        self.reg_charge[r] = self.reg_run[r] = 0.0
        self.hero_respawn[owner] = 0.0
        self.hero_flee[owner] = False
        self._set_home([r])
        self._apply_hero_stats(owner)
        self.hp[self.reg_unit(r)] = self.heroes[owner].hp_max            # PV au maximum de son niveau
        self.heroes[owner].mana = self.heroes[owner].mana_max            # ... et mana plein
        return True

    # ------------------------------------------------------------------ sorts des héros (étape H4)
    def cast(self, owner: int, slot: int, x: float | None = None, y: float | None = None,
             reg: int | None = None, to: tuple[float, float] | None = None) -> dict | None:
        """Le héros de ce commandant lance son sort `slot` (vers x, y pour un sort ciblé, ramené à sa portée ; `reg` :
        régiment désigné, pour les sorts qui en acceptent un, voir HeroMechanic.pick ; `to` : fin d'un tracé).
        Refusé (None) : partie pas en cours, héros mort, niveau, recharge, mana, bond vers une case impraticable.
        Renvoie l'effet visuel à diffuser à tous (message `fx`)."""
        if self.phase not in (PHASE_PAUSE, PHASE_WAVE) or not 0 <= owner < OWNERS:
            return None
        h, r = self.heroes[owner], int(self.hero_reg[owner])
        u = self.reg_unit(r) if self.reg_hero[r] and self.reg_state[r] == REG_LINE else -1
        if u < 0 or not h.can_cast(slot) or (h.mechanic is not None and h.mechanic.blocks_cast()):
            return None
        sp = h.spells[slot]
        if h.mechanic is not None and h.mechanic.refuses(sp):
            return None
        hx, hy = float(self.x[u]), float(self.y[u])
        target, reach = h.target_of(sp)                         # la mécanique peut demander de viser (tarot)
        if target == "point":
            if x is None or y is None:
                return None
            d = math.hypot(x - hx, y - hy)
            if d > reach:                                       # trop loin : au bout de la portée, dans sa direction
                x, y = hx + (x - hx) * reach / d, hy + (y - hy) * reach / d
            x, y = min(max(x, 0.0), self.w - 1.0), min(max(y, 0.0), self.h - 1.0)
            if any(isinstance(e, Dash) for e in sp.effects) and self.blocked[int(x // CELL), int(y // CELL)]:
                return None
        else:
            x, y = hx, hy
        if h.mechanic is not None:
            h.mechanic.to = to
        if h.mechanic is not None and not h.mechanic.pick(self, owner, sp, x, y, reg):
            return None
        h.mana -= sp.mana
        h.cooldowns[slot] = sp.cooldown * (1.0 - min(0.5, h.stats.get(Stat.COOLDOWN_REDUCTION, 0.0)))
        if sp.delay > 0:
            self.pending.append((sp.delay, owner, sp, x, y, h.level))
        else:
            self._apply_spell(owner, sp, x, y, h.level)
        self.relics.cast(owner, slot, sp.mana)
        return {"t": "fx", "spell": sp.id, "owner": owner, "x": round(x), "y": round(y), "from": [round(hx), round(hy)],
                "r": sp.radius, "delay": sp.delay}

    def _apply_spell(self, owner: int, sp: SpellDef, x: float, y: float, level: int) -> None:
        """Applique les briques du sort, dans l'ordre (voir content/spells.py). Les dégâts sont mis de côté et comptés
        au prochain pas avec les autres (même armure, mêmes morts, or et XP au lanceur)."""
        for e in sp.effects:
            if isinstance(e, Dash):
                r = int(self.hero_reg[owner])
                u = self.reg_unit(r) if self.reg_hero[r] and self.reg_state[r] == REG_LINE else -1
                if u < 0:
                    return
                self.x[u], self.y[u] = x, y
                self.vx[u] = self.vy[u] = 0.0
                self.reg_cx[r], self.reg_cy[r] = self.reg_tx[r], self.reg_ty[r] = x, y
                self.reg_moving[r] = False
                self.reg_path[r] = []
                self._set_home([r])
            elif isinstance(e, Damage):
                mons = np.flatnonzero(self.alive & (self.team == 1))
                hit = mons[np.hypot(self.x[mons] - x, self.y[mons] - y) <= sp.radius]
                self.spell_dmg[hit] += e.at(level) * self.forge.force(owner)
                self.spell_by[hit] = owner
                self._blame(hit, owner, HERO)
            elif isinstance(e, Play):
                mech = self.heroes[owner].mechanic
                if mech is not None:
                    mech.on_cast(self, owner, sp, e, level, x, y)
            elif isinstance(e, Rally):
                regs = np.flatnonzero((self.reg_state == REG_LINE) & (self.reg_alive > 0) & ~self.reg_hero
                                      & (np.hypot(self.reg_cx - x, self.reg_cy - y) <= sp.radius))
                self.reg_morale[regs] = np.minimum(self.reg_max_morale[regs], self.reg_morale[regs] + e.morale)
                if e.heal > 0 and e.duration > 0:          # soin PROGRESSIF (_update_regen) ; relancé = reprend à zéro
                    self.reg_regen[regs] = e.heal / e.duration
                    self.reg_healer[regs] = (owner, HERO)
                    self.reg_regen_t[regs] = e.duration

    # ---- services pour les mécaniques des héros (content/mechanics.py) : seul moyen qu'elles ont de toucher au monde
    def hero_position(self, owner: int) -> tuple[float, float] | None:
        """Position du héros vivant de ce commandant, None s'il est mort."""
        u = int(self._hero_units()[owner])
        return (float(self.x[u]), float(self.y[u])) if u >= 0 else None

    def over_perch(self, x: float, y: float) -> bool:
        """Vrai au-dessus d'un obstacle, ou d'un endroit que la horde à pied ne peut pas atteindre."""
        return bool(self.perch[min(max(int(x // CELL), 0), self.cols - 1), min(max(int(y // CELL), 0), self.rows - 1)])

    def nearest_ground(self, x: float, y: float) -> tuple[float, float]:
        """Milieu de la case de terrain libre la plus proche, si possible à une case au moins des obstacles."""
        free = ~_dilate(self.perch, 1)
        i, j = np.nonzero(free if free.any() else ~self.perch)
        if not len(i):
            return x, y
        cx, cy = (i + 0.5) * CELL, (j + 0.5) * CELL
        k = int(np.argmin((cx - x) ** 2 + (cy - y) ** 2))
        return float(cx[k]), float(cy[k])

    def nearest_monster(self, x: float, y: float, radius: float) -> tuple[float, float] | None:
        """Position du monstre le plus proche de (x, y) dans le rayon, None s'il n'y en a pas."""
        mons = np.flatnonzero(self.alive & (self.team == 1))
        if not len(mons):
            return None
        d = np.hypot(self.x[mons] - x, self.y[mons] - y)
        i = int(np.argmin(d))
        return (float(self.x[mons[i]]), float(self.y[mons[i]])) if d[i] <= radius else None

    def zone_damage(self, owner: int, x: float, y: float, radius: float, amount: float) -> None:
        """Dégâts aux monstres du rayon, comptés au prochain pas avec les autres (or et XP des tués à `owner`)."""
        mons = np.flatnonzero(self.alive & (self.team == 1))
        hit = mons[np.hypot(self.x[mons] - x, self.y[mons] - y) <= radius]
        self.spell_dmg[hit] += amount * self.forge.force(owner)
        self.spell_by[hit] = owner
        self._blame(hit, owner, HERO)

    def _blame(self, units: np.ndarray | int, owner: np.ndarray | int, src: int) -> None:
        """Note qui blesse ces unités par un sort ou une compétence (tableau des scores)."""
        self.spell_src[units] = owner * sc.N_SRC + src

    def monsters_near(self, x: float, y: float, radius: float) -> np.ndarray:
        """Unités des monstres du rayon."""
        return self.monsters_along(x, y, x, y, radius)

    def monsters_along(self, ax: float, ay: float, bx: float, by: float, radius: float) -> np.ndarray:
        """Unités des monstres à moins de `radius` du segment A -> B (traînée de feu)."""
        mons = np.flatnonzero(self.alive & (self.team == 1))
        dx, dy = bx - ax, by - ay
        px, py = self.x[mons] - ax, self.y[mons] - ay
        t = np.clip((px * dx + py * dy) / max(dx * dx + dy * dy, 1e-9), 0.0, 1.0)
        return mons[np.hypot(px - t * dx, py - t * dy) <= radius]

    def monsters_in_cone(self, x: float, y: float, ux: float, uy: float, length: float, half: float) -> np.ndarray:
        """Unités des monstres du cône de sommet (x, y), d'axe (ux, uy) (unitaire) et de demi-angle `half` (rad)."""
        mons = self.monsters_near(x, y, length)
        dx, dy = self.x[mons] - x, self.y[mons] - y
        return mons[dx * ux + dy * uy >= np.hypot(dx, dy) * math.cos(half) - 1e-6]

    def hit_units(self, owner: int, units: np.ndarray, amount: float | np.ndarray, src: int | None = None,
                  raw: bool = False) -> None:
        """Dégâts à ces unités (sans doublon), comptés au prochain pas ; or et XP des tués à `owner`. `amount` : le
        même pour toutes, ou un par unité. `src` : type de troupe qui frappe, pour le tableau des scores (absent = le
        régiment dont la compétence est en cours, sinon le héros). `raw` : montant déjà à l'échelle des monstres (part
        de leurs PV) : les Armes de la forge ne s'y ajoutent pas."""
        self.spell_dmg[units] += amount if raw else amount * self.forge.force(owner)
        self.spell_by[units] = owner
        self._blame(units, owner, self.hit_src if src is None else src)

    def slow_units(self, units: np.ndarray, mult: float, secs: float) -> None:
        """Ralentit ces unités (vitesse de marche ET d'attaque x `mult`) ; le plus fort et le plus long l'emportent."""
        self.slow_m[units] = np.minimum(self.slow_m[units], mult)
        self.slow_t[units] = np.maximum(self.slow_t[units], secs)
        self.slow[units] = np.where(self.ice_t[units] > 0, 0.0, self.slow_m[units])

    def weaken_units(self, units: np.ndarray, mult: float, secs: float) -> None:
        """Rend ces MONSTRES vulnérables : dégâts reçus (de tout le monde) x `mult` pendant `secs`."""
        self.u_taken[units] = np.maximum(self.u_taken[units], mult)
        self.vuln_t[units] = np.maximum(self.vuln_t[units], secs)

    def taunt_units(self, owner: int, units: np.ndarray, secs: float) -> None:
        """PROVOCATION : ces monstres (sauf les boss) ne s'en prennent plus qu'au héros de `owner`."""
        units = units[~IS_BOSS[self.kind[units]] & ~CAMPS[self.kind[units]]]
        self.taunt_t[units], self.taunt_by[units] = secs, owner

    def _taunted(self, mons: np.ndarray, m_target: np.ndarray) -> None:
        """Cible des monstres provoqués : le héros dès qu'il est à portée ; sinon personne (ils vont à lui), sauf si la
        ligne leur barre la route : ils frappent alors ce qu'ils ont devant eux."""
        k = np.flatnonzero((self.taunt_t[mons] > 0) & (self.ice_t[mons] <= 0))
        if not len(k):
            return
        u = self._hero_units()[self.taunt_by[mons[k]]]
        k, u = k[u >= 0], u[u >= 0]
        k, u = k[~self.u_air[u]], u[~self.u_air[u]]
        m = mons[k]
        dx, dy = self.x[u] - self.x[m], self.y[u] - self.y[m]
        d = np.hypot(dx, dy) + 1e-6
        near = d <= self.ks[self.kind[m], REACH] + TAUNT_REACH
        ax = np.clip(self.x[m] + dx / d * CELL / 2, 0, self.w - 1)
        ay = np.clip(self.y[m] + dy / d * CELL / 2, 0, self.h - 1)
        barred = self._occ[_occ_index(ax, ay, self.orows)] & (self.ks[self.kind[m], FLY] <= 0)
        m_target[k] = np.where(near, u, np.where(barred, m_target[k], -1))

    def _taunt_steer(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> None:
        """Les monstres provoqués marchent droit sur le héros."""
        k = np.flatnonzero(self.taunt_t[mons] > 0)
        if len(k):
            u = self._hero_units()[self.taunt_by[mons[k]]]
            k, u = k[u >= 0], u[u >= 0]
            dx[k], dy[k] = self.x[u] - self.x[mons[k]], self.y[u] - self.y[mons[k]]

    def troop_regs(self) -> np.ndarray:
        """Par régiment : une troupe (pas un héros) qui tient la ligne ?"""
        return (self.reg_state == REG_LINE) & ~self.reg_hero & (self.reg_alive > 0)

    def mend_units(self, owner: int, units: np.ndarray, part: float) -> None:
        """Le héros de `owner` rend à ces soldats cette part de leurs PV max."""
        if len(units):
            sc.healed(self, units, part * self.ks[self.kind[units], HP], owner, HERO)

    def mend_reg(self, owner: int, reg: int, amount: float) -> float:
        """Il rend `amount` PV en tout à ce régiment, aux plus blessés en proportion. Renvoie les PV vraiment rendus."""
        u = np.flatnonzero(self.alive & (self.team == 0) & (self.reg == reg))
        miss = np.maximum(0.0, self.ks[self.kind[u], HP] - self.hp[u])
        total = float(miss.sum())
        if total <= 0:
            return 0.0
        given = min(amount, total)
        sc.healed(self, u, miss * given / total, owner, HERO)
        return given

    def _light_bands(self, x: np.ndarray, y: np.ndarray) -> list[tuple[dict, np.ndarray]]:
        """Pour chaque mur de lumière : lesquels de ces points sont dans son épaisseur ?"""
        out = []
        for w in self.light_walls:
            ox, oy = x - w["x"], y - w["y"]
            out.append((w, (np.abs(ox * w["nx"] + oy * w["ny"]) <= BLOCK_R + OCELL)
                        & (np.abs(ox * w["tx"] + oy * w["ty"]) <= w["half"] + BLOCK_R + OCELL)))
        return out

    def _light_occ(self, occ: np.ndarray) -> None:
        """Ajoute les murs de lumière à la grille d'occupation (comme une ligne de soldats bien serrée)."""
        for w in self.light_walls:
            t = np.linspace(-w["half"], w["half"], int(2 * w["half"] // OCELL) + 1)
            px, py = w["x"] + w["tx"] * t, w["y"] + w["ty"] * t
            ok = (px >= 0) & (py >= 0) & (px < self.w) & (py < self.h)
            base = _occ_index(px[ok], py[ok], self.orows)
            for off in self.disc_flat:
                occ[base + off] = True

    def strike_units(self, owner: int, units: np.ndarray, amount: float) -> float:
        """`hit_units`, qui renvoie les PV vraiment retirés (vulnérabilité comprise ; rien pour ce qui dépasse la vie
        d'un mourant)."""
        if not len(units):
            return 0.0
        k = self.u_taken[units]
        left = np.maximum(0.0, self.hp[units] - self.spell_dmg[units] * k)
        self.hit_units(owner, units, amount)
        return float(np.minimum(left, amount * self.forge.force(owner) * k).sum())

    def freeze_units(self, units: np.ndarray, secs: float, boss_slow: float) -> np.ndarray:
        """Gèle ces unités sur place (ni marche, ni attaque, ni poussée de la foule) ; un boss est seulement ralenti.
        Renvoie les unités vraiment gelées."""
        boss = IS_BOSS[self.kind[units]]
        self.slow_units(units[boss], boss_slow, secs)
        units = units[~boss]
        self.ice_t[units] = np.maximum(self.ice_t[units], secs)
        self.slow[units] = 0.0
        return units

    def clear_run(self, x: float, y: float, ang: float, dist: float, step: float) -> float:
        """Distance libre (<= `dist`) en ligne droite avant un obstacle du terrain ou le bord de la carte."""
        dx, dy, d = math.cos(ang), math.sin(ang), 0.0
        while d < dist:
            n = min(dist, d + step)
            px, py = x + dx * n, y + dy * n
            if not (2 <= px < self.w - 2 and 2 <= py < self.h - 2) or self.blocked[int(px // CELL), int(py // CELL)]:
                break
            d = n
        return d

    def ignite_units(self, owner: int, units: np.ndarray, dps: float, secs: float) -> None:
        """Enflamme ces monstres : `dps` dégâts par seconde pendant `secs` (ne s'additionne pas)."""
        self.burn_dps[units] = np.maximum(np.where(self.burn_t[units] > 0, self.burn_dps[units], 0.0), dps)
        self.burn_t[units] = np.maximum(self.burn_t[units], secs)
        self.burn_by[units] = owner

    def knock_units(self, x: float, y: float, units: np.ndarray, dist: float) -> None:
        """Projette ces unités de `dist` px loin de (x, y), en glissant (vitesse max du protocole) ; les boss, les
        héros et les fuyards ne bougent pas. Le terrain et les lignes arrêtent les corps comme d'habitude. (x, y) : le
        même point pour toutes, ou un par unité."""
        keep = ~IS_BOSS[self.kind[units]] & (self.kind[units] != HERO) & ~CAMPS[self.kind[units]]
        units = units[keep]
        if np.ndim(x):
            x, y = x[keep], y[keep]
        dx, dy = self.x[units] - x, self.y[units] - y
        d = np.hypot(dx, dy) + 1e-6
        self.kb_vx[units], self.kb_vy[units] = dx / d * MAX_UNIT_SPEED, dy / d * MAX_UNIT_SPEED
        self.kb_t[units] = dist / MAX_UNIT_SPEED

    def troops_near(self, x: float, y: float, radius: float) -> np.ndarray:
        """Unités des soldats de tous les commandants qui tiennent la ligne dans le rayon (héros exclus)."""
        sold = np.flatnonzero(self.alive & (self.team == 0) & (self.kind != HERO))
        sold = sold[self.reg_state[self.reg[sold]] == REG_LINE]
        return sold[np.hypot(self.x[sold] - x, self.y[sold] - y) <= radius]

    def ally_in_reach(self, reg: int, x: float, y: float, reach: float) -> bool:
        """Régiment d'un commandant quelconque, en ligne, dont un soldat au moins est à `reach` px de (x, y) ?"""
        if not 0 <= reg < len(self.reg_state) or self.reg_state[reg] != REG_LINE or self.reg_hero[reg]:
            return False
        u = np.flatnonzero(self.alive & (self.team == 0) & (self.reg == reg))
        return bool(len(u)) and float(np.hypot(self.x[u] - x, self.y[u] - y).min()) <= reach

    def bleed_reg(self, reg: int, fraction: float) -> tuple[float, float]:
        """Chaque soldat du régiment perd cette part de ses PV max, sans jamais en mourir (il reste 1 PV). Renvoie le
        milieu du régiment."""
        u = np.flatnonzero(self.alive & (self.team == 0) & (self.reg == reg))
        self.hp[u] = np.maximum(np.minimum(1.0, self.hp[u]), self.hp[u] - fraction * self.ks[self.kind[u], HP])
        return float(self.x[u].mean()), float(self.y[u].mean())

    def replan_hero(self, owner: int) -> None:
        """Le héros vient de se mettre à voler, ou de se poser : son ordre en cours change de route."""
        r = int(self.hero_reg[owner])
        if self.reg_moving[r]:
            self._plan_path(r)

    def hold_hero(self, owner: int, lock: bool, mute: bool = False, air: bool = False) -> None:
        """État du héros pendant un sort : `lock` = il ne marche plus (un ordre reçu attend la fin), `mute` = il ne
        frappe plus, `air` = en l'air, hors d'atteinte. Tout à False = il redevient normal."""
        self.reg_lock[self.hero_reg[owner]] = lock
        if (u := self.hero_unit(owner)) >= 0:
            self.u_mute[u], self.u_air[u] = mute or air, air

    def stop_hero(self, owner: int, x: float, y: float) -> None:
        """Oublie l'ordre en cours : son objectif devient (x, y)."""
        r = int(self.hero_reg[owner])
        self.reg_tx[r], self.reg_ty[r] = x, y
        self.reg_moving[r] = False
        self.reg_path[r] = []
        self._set_home([r])

    def hero_marches(self, owner: int) -> bool:
        """Un ordre de marche l'emmène (ou l'attend)."""
        return bool(self.reg_moving[self.hero_reg[owner]])

    def carry_hero(self, owner: int, x: float, y: float, face: float) -> None:
        """Pose le héros en (x, y) sans toucher à ses ordres (vol piloté par sa mécanique)."""
        r, u = int(self.hero_reg[owner]), self.hero_unit(owner)
        self.x[u], self.y[u] = x, y
        self.vx[u] = self.vy[u] = 0.0
        self.reg_cx[r], self.reg_cy[r], self.reg_face[r] = x, y, face

    def shield_hero(self, owner: int, on: bool) -> None:
        """Rend le héros invulnérable (`on`) ou de nouveau vulnérable. Les monstres le visent toujours."""
        if (u := self.hero_unit(owner)) >= 0:
            self.u_safe[u] = on

    def heal_hero(self, owner: int, amount: float) -> None:
        """Rend des PV au héros vivant (jamais au-delà de son maximum)."""
        if (u := self.hero_unit(owner)) >= 0 and self.hp[u] > 0:
            self.hp[u] = max(self.hp[u], min(self.heroes[owner].hp_max, self.hp[u] + amount * self.forge.heal[owner]))

    def refresh_hero(self, owner: int, hp_mult: float = 1.0) -> None:
        """Un modificateur du héros vient de changer (sort temporaire) : statistiques recalculées et recopiées ; ses PV
        actuels sont multipliés par `hp_mult` (il reste au moins 1 PV : ce n'est pas une blessure)."""
        self.heroes[owner].refresh()
        if (u := self.hero_unit(owner)) >= 0 and hp_mult != 1.0 and self.hp[u] > 0:
            self.hp[u] = max(1.0, self.hp[u] * hp_mult)
        self._apply_hero_stats(owner)

    def _update_status(self, dt: float) -> None:
        """Altérations d'état : la brûlure blesse (or et XP à celui qui l'a posée), le ralenti s'efface."""
        lit = np.flatnonzero((self.burn_t > 0) & self.alive)
        if len(lit):
            self.spell_dmg[lit] += (self.burn_dps[lit] * np.minimum(dt, self.burn_t[lit])
                                    * self.forge.force(self.burn_by[lit]))
            new = lit[(self.spell_src[lit] < 0) & (self.burn_by[lit] >= 0)]
            self._blame(new, self.burn_by[new], HERO)            # (seuls des héros mettent le feu)
            self.spell_by[lit] = np.where(self.spell_by[lit] >= 0, self.spell_by[lit], self.burn_by[lit])
            self.burn_t[lit] = np.maximum(0.0, self.burn_t[lit] - dt)
        slowed = np.flatnonzero(self.slow_t > 0)
        if len(slowed):
            self.slow_t[slowed] -= dt
            over = slowed[self.slow_t[slowed] <= 0]
            self.slow_m[over] = 1.0
            self.slow[over] = np.where(self.ice_t[over] > 0, 0.0, 1.0)
        iced = np.flatnonzero(self.ice_t > 0)
        if len(iced):
            self.ice_t[iced] -= dt
            over = iced[self.ice_t[iced] <= 0]
            self.slow[over] = self.slow_m[over]            # dégelé, peut-être encore ralenti
        self.taunt_t = np.maximum(0.0, self.taunt_t - dt)
        weak = np.flatnonzero(self.vuln_t > 0)
        if len(weak):
            self.vuln_t[weak] -= dt
            self.u_taken[weak[self.vuln_t[weak] <= 0]] = 1.0

    def _ruffle(self, sold: np.ndarray, drift: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Un héros volant qui se déplace bouscule les soldats sous ses ailes : vitesse ajoutée à chacun (vers
        l'extérieur), qui s'annule quand le soldat est déjà à RUFFLE_MAX px de sa place (`drift`) : les rangs se
        défont un peu puis se reforment seuls, la ligne ne s'ouvre pas."""
        px, py = np.zeros(len(sold)), np.zeros(len(sold))
        for u in np.flatnonzero(self.u_fly & self.alive & ~self.u_air):
            if not self.reg_moving[self.reg[u]] or self.reg_lock[self.reg[u]]:
                continue
            dx, dy = self.x[sold] - self.x[u], self.y[sold] - self.y[u]
            d = np.hypot(dx, dy) + 1e-6
            w = RUFFLE_PUSH * np.clip(1.0 - d / RUFFLE_R, 0.0, 1.0) * np.clip(1.0 - drift / RUFFLE_MAX, 0.0, 1.0)
            px += dx / d * w
            py += dy / d * w
        px[self.u_fly[sold]] = py[self.u_fly[sold]] = 0.0
        return px, py

    def _lure(self, sold: np.ndarray) -> np.ndarray:
        """Soldats que la horde peut poursuivre au sol : pas un héros en l'air, ni posé au-dessus d'un rocher."""
        f = self.u_fly[sold]
        if not f.any():
            return sold
        cx = np.clip((self.x[sold] // CELL).astype(np.int64), 0, self.cols - 1)
        cy = np.clip((self.y[sold] // CELL).astype(np.int64), 0, self.rows - 1)
        return sold[~(f & (self.u_air[sold] | self.blocked[cx, cy]))]

    def _gold_mult(self) -> np.ndarray:
        """Multiplicateur d'or par commandant : AI_GOLD_MULT pour une IA, 1 pour un joueur."""
        m = np.full(OWNERS, self.s.ai_gold)
        for o in self.humans:
            m[o] = 1.0
        return m

    def grant_gold(self, owner: int, amount: float) -> None:
        """De l'or au commandant (compté dans l'or gagné de la partie)."""
        if amount > 0:
            self.gold[owner] += amount
            self.gold_earned[owner] += amount

    def regs_in_zone(self, x: float, y: float, radius: float) -> np.ndarray:
        """Régiments en ligne dont le centre est dans le rayon (tous les commandants, héros exclus)."""
        return np.flatnonzero((self.reg_state == REG_LINE) & (self.reg_alive > 0) & ~self.reg_hero
                              & (np.hypot(self.reg_cx - x, self.reg_cy - y) <= radius))

    def rally_zone(self, owner: int, x: float, y: float, radius: float, morale: float) -> None:
        """+ moral (jusqu'au max) aux régiments alliés en ligne dans le rayon (tous les commandants, héros exclus)."""
        self.lift_regs(self.regs_in_zone(x, y, radius), morale)

    def lift_regs(self, regs: np.ndarray, morale: float) -> None:
        """+ moral à ces régiments, jusqu'à leur maximum."""
        self.reg_morale[regs] = np.minimum(self.reg_max_morale[regs], self.reg_morale[regs] + morale)

    def charge_regs(self, regs: np.ndarray) -> None:
        """Ces régiments, ceux de mêlée qui savent charger, retrouvent leur bonus de charge."""
        go = regs[(self.ks[self.reg_kind[regs], REACH] < 60) & (FORM_CHARGE[self.reg_form[regs]] > 0)]
        self.reg_charge[go] = CHARGE_TIME

    def _mark_loot(self, dead: np.ndarray) -> None:
        """Or de ces monstres tués, augmenté dans les zones de butin : `bonus` pour ceux qui les tuent, et la moitié en
        plus au Taiko, dans la limite de `room`. Avec `prize`, un boss rapporte le double, hors limite."""
        self.loot[:] = self.night_gold
        for z in self.loot_zones:
            k = dead[np.hypot(self.x[dead] - z["x"], self.y[dead] - z["y"]) <= z["r"]]
            gold = GOLD_BY_KIND[self.kind[k]]
            boss = IS_BOSS[self.kind[k]] & z["prize"]
            plain = float(gold[~boss].sum()) * z["bonus"]
            if gold.sum() <= 0:
                continue
            part = min(1.0, z["room"] / plain) if plain > 0 else 0.0
            self.loot[k] += np.where(boss, max(1.0, z["bonus"]), z["bonus"] * part)
            extra = plain * part + float(gold[boss].sum())
            z["room"] -= plain * part
            z["paid"] += extra
            self.grant_gold(z["owner"], extra / 2)

    def gold_of(self, owner: int) -> float:
        return float(self.gold[owner])

    def spend_gold(self, owner: int, amount: float) -> bool:
        """Retire de l'or au commandant ; refusé (False) s'il n'en a pas assez."""
        if amount < 0 or self.gold[owner] < amount:
            return False
        self.gold[owner] -= amount
        return True

    def refund_gold(self, owner: int, amount: float) -> None:
        """Rend de l'or déjà dépensé (il ne compte pas comme gagné)."""
        self.gold[owner] += amount

    def troops_zone(self, owner: int, x: float, y: float, radius: float, fraction: float) -> int:
        """Le héros de `owner` soigne de cette part de leurs PV max les soldats de tous les commandants dans le rayon
        (héros exclus). Renvoie le nombre de soldats touchés."""
        sold = np.flatnonzero(self.alive & (self.team == 0) & (self.kind != HERO))
        sold = sold[np.hypot(self.x[sold] - x, self.y[sold] - y) <= radius]
        if len(sold):
            sc.healed(self, sold, fraction * self.ks[self.kind[sold], HP], owner, HERO)
        return len(sold)

    def strongest_monster(self, x: float, y: float, radius: float) -> int | None:
        """Unité du monstre aux PV actuels les plus élevés dans le rayon, None s'il n'y en a pas."""
        mons = np.flatnonzero(self.alive & (self.team == 1) & ~CAMPS[self.kind])
        mons = mons[np.hypot(self.x[mons] - x, self.y[mons] - y) <= radius]
        return int(mons[int(np.argmax(self.hp[mons]))]) if len(mons) else None

    def hit_unit(self, owner: int, u: int, amount: float, src: int | None = None, raw: bool = False) -> None:
        """Dégâts à UNE unité (monstre ou héros), comptés au prochain pas ; l'or et l'XP du tué vont à `owner`."""
        self.spell_dmg[u] += amount if raw else amount * self.forge.force(owner)
        self.spell_by[u] = owner
        self._blame(u, owner, self.hit_src if src is None else src)

    def unit_max_hp(self, u: int) -> float:
        """PV max de l'unité (de son type ; pour un héros, ceux du type de base)."""
        return float(self.champions.max_hp(np.array([u]))[0])

    def hero_unit(self, owner: int) -> int:
        """Unité du héros vivant de ce commandant, -1 s'il est mort."""
        return int(self._hero_units()[owner])

    def give_gold(self, owner: int, to: int, amount: int) -> bool:
        """Don d'or d'un joueur à un autre commandant (joueur ou IA), pendant la partie seulement. L'or donné ne
        compte pas comme « gagné » et n'est pas multiplié par le bonus d'IA."""
        if (owner not in self.humans or not 0 <= to < OWNERS or to == owner or amount <= 0
                or self.phase not in (PHASE_PAUSE, PHASE_WAVE) or not self.spend_gold(owner, amount)):
            return False
        self.gold[to] += amount
        self.scores.given[owner] += amount
        self.notify(owner, f"Vous donnez {amount} or à {self.human_name(to)}.")
        self.notify(to, f"{self.human_name(owner)} vous donne {amount} or.")
        return True

    def human_name(self, owner: int) -> str:
        return self.humans.get(owner, f"Commandant {owner + 1}")

    def notify(self, owner: int, text: str) -> None:
        """Petit message à un seul commandant (ignoré si c'est une IA : main.py ne l'envoie qu'aux humains)."""
        self.private_out.append((owner, {"t": "notice", "text": text}))

    def ask(self, src: int, dst: int, kind: str, text: str, on_yes, secs: float = 15.0) -> bool:
        """Demande entre commandants (étape G, docs/HEROES_DESIGN.md § 9). Une IA accepte tout de suite ; un humain
        reçoit `{"t": "prompt", "id", "text", "secs"}` et répond par `prompt_answer` (`answer_prompt`) ; sans réponse
        dans le délai, c'est un refus. `on_yes()` est appelé si accepté. Un seul duel en attente par demandeur."""
        if dst == src or not 0 <= dst < OWNERS:
            return False
        if dst not in self.humans:
            on_yes()
            return True
        if any(p["src"] == src and p["kind"] == kind for p in self.prompts.values()):
            return False
        self.prompt_seq += 1
        self.prompts[self.prompt_seq] = {"src": src, "dst": dst, "kind": kind, "left": secs, "yes": on_yes}
        self.private_out.append((dst, {"t": "prompt", "id": self.prompt_seq, "text": text, "secs": secs}))
        return True

    def answer_prompt(self, owner: int, pid: int, ok: bool) -> bool:
        p = self.prompts.get(pid)
        if p is None or p["dst"] != owner:
            return False
        del self.prompts[pid]
        if ok:
            p["yes"]()
        else:
            self.notify(p["src"], f"{self.human_name(owner)} refuse.")
        return True

    def _update_prompts(self, dt: float) -> None:
        for pid in [k for k, p in self.prompts.items() if p["left"] - dt <= 0]:
            p = self.prompts.pop(pid)
            self.notify(p["src"], f"{self.human_name(p['dst'])} n'a pas répondu.")
        for p in self.prompts.values():
            p["left"] -= dt

    def emit_fx(self, fx: dict) -> None:
        """Effet visuel à montrer à tous (message `fx`) ; main.py vide cette liste à chaque pas."""
        self.fx_out.append(fx)

    def hero_input(self, owner: int, data: dict[str, int]) -> bool:
        """Message `hero_input` du client, relayé à la mécanique du héros (refusé : hors partie, héros sans mécanique,
        ou mécanique qui ne le comprend pas)."""
        if self.phase not in (PHASE_PAUSE, PHASE_WAVE) or not 0 <= owner < OWNERS:
            return False
        mech = self.heroes[owner].mechanic
        return mech is not None and mech.on_input(self, owner, data)

    def set_hero(self, owner: int, hero_id: str) -> bool:
        """Choisir son héros (étape H6) : au salon ou avant la première vague ; il repart du niveau 1."""
        if hero_id not in HEROES or not 0 <= owner < OWNERS or owner not in self.humans or not self.picks_open():
            return False
        self.hero_pick[owner] = hero_id
        self.heroes[owner] = Hero(owner, HEROES[hero_id])
        if self.reg_state[self.hero_reg[owner]] == REG_LINE:
            self.hold_hero(owner, False)                     # fin d'un vol, d'une brume ou d'un halo de l'ancien héros
            self.shield_hero(owner, False)
            self._apply_hero_stats(owner)
            self.hp[self.reg_unit(int(self.hero_reg[owner]))] = self.heroes[owner].hp_max
        return True

    def _update_spells(self, dt: float) -> None:
        """Recharges, mana (plus vite près du QG, comme les PV) et effets retardés arrivés à échéance."""
        self._update_prompts(dt)
        units = self._hero_units()
        for owner, h in enumerate(self.heroes):
            u = int(units[owner])
            near = u >= 0 and math.hypot(self.x[u] - self.bx, self.y[u] - self.by) < HERO_REGEN_R
            h.tick(dt, HERO_REGEN * h.mana_max if near else 0.0)
        if self.pending:
            due = [p for p in self.pending if p[0] <= dt]
            self.pending = [(t - dt, *rest) for t, *rest in self.pending if t > dt]
            for _, owner, sp, x, y, level in due:
                self._apply_spell(owner, sp, x, y, level)

    def reg_unit(self, r: int) -> int:
        """Première unité vivante du régiment r (pour un héros : lui), -1 s'il n'en a pas."""
        idx = np.flatnonzero(self.alive & (self.reg == r))
        return int(idx[0]) if len(idx) else -1

    def _apply_hero_stats(self, owner: int, hp_gain: float = 0.0) -> None:
        """Recopie les statistiques résolues du héros dans les tableaux de la simulation : multiplicateurs de son unité
        (attaque, armure, vitesse) et pas de son régiment. `hp_gain` : PV max gagnés (montée de niveau), ajoutés aussi
        à ses PV actuels. Sans effet sur un héros mort (sa réapparition rappelle cette fonction)."""
        h, r = self.heroes[owner], int(self.hero_reg[owner])
        speed = h.stat(Stat.MOVE_SPEED) * self.s.troop_speed
        self.reg_speed[r] = speed / MARCH_SPEED                         # le « bloc » va au pas du héros
        flies = h.defn.flies or (h.mechanic is not None and h.mechanic.flying)
        self.reg_fly[r] = flies
        u = self.reg_unit(r) if self.reg_hero[r] and self.reg_state[r] == REG_LINE else -1
        if u < 0:
            return
        self.u_fly[u] = flies
        self.u_reach[u] = h.stat(Stat.RANGE) if h.stat(Stat.RANGE) > self.ks[HERO, REACH] else 0.0
        self.u_leech[u] = h.stat(Stat.LIFESTEAL)
        # Coups portés par sa mécanique (espacés, en zone) : aucun dégât continu
        own = h.mechanic is not None and h.mechanic.own_blows
        self.u_atk[u] = 0.0 if own else h.stat(Stat.ATTACK) / self.ks[HERO, DPS]
        self.u_taken[u] = 100.0 / (100.0 + max(0.0, h.stat(Stat.ARMOR)))
        self.u_speed[u] = speed / self.ks[HERO, SPEED]
        self.hp[u] = min(h.hp_max, self.hp[u] + hp_gain)

    def grant_xp(self, owner: int, amount: float) -> int:
        """Donne de l'XP au héros d'un commandant (vivant ou mort) ; applique la montée de niveau. Renvoie le nombre de
        niveaux gagnés."""
        h = self.heroes[owner]
        before = h.hp_max
        gained = h.gain_xp(amount)
        if gained:
            if owner not in self.humans:                     # un héros IA dépense ses points tout de suite
                h.auto_learn()
            self._apply_hero_stats(owner, hp_gain=h.hp_max - before)
        return gained

    def allowed_forms(self, r: int) -> tuple[int, ...]:
        """Formations permises à un régiment (la 1re = par défaut) : celles de son type ; un mixte, ligne ou colonne ;
        un héros, aucune autre que la sienne."""
        if self.reg_hero[r]:
            return (LINE,)
        if self.reg_mixed[r]:
            return (LINE, COLUMN)
        return KIND_FORMS[int(self.reg_kind[r])]

    def set_formation(self, owner: int, regs: list[int], form: int) -> list[int]:
        """Les régiments donnés (à ce commandant, en ligne ou en train de se rassembler) qui ont droit à cette
        formation la prennent tout de suite : leurs soldats rejoignent leurs nouvelles places. Renvoie ceux-là."""
        done = []
        for r in dict.fromkeys(regs):
            if not 0 <= r < len(self.reg_state) or self.reg_owner[r] != owner:
                continue
            if self.reg_state[r] not in (REG_LINE, REG_REFORM) or form not in self.allowed_forms(r):
                continue
            self.reg_form[r] = form
            done.append(r)
        return done

    @property
    def reg_loose(self) -> np.ndarray:
        """Mixtes où aucun type ne domine : pas de compétence."""
        return self.reg_mixed & ~self.reg_core

    def use_ability(self, owner: int, regs: list[int], slot: int, x: float | None = None,
                    y: float | None = None) -> int:
        """Compétence de troupe `slot` (0-3) lancée par chacun des régiments donnés qui la possèdent, en ligne, prêts
        (recharge finie, pas d'autre effet temporaire en cours). Un régiment MIXTE n'a que celle d'un type qui y domine.
        Une compétence VISÉE (barricade) est lancée au point (x, y) par UN régiment : le plus proche qui est prêt.
        Renvoie le nombre de régiments qui l'ont lancée."""
        if self.phase not in (PHASE_PAUSE, PHASE_WAVE) or not 0 <= owner < OWNERS or not 0 <= slot < 4:
            return 0
        n, why = 0, None
        regs = [r for r in dict.fromkeys(regs) if 0 <= r < len(self.reg_state)]
        if x is not None and y is not None:
            regs.sort(key=lambda r: math.hypot(self.reg_cx[r] - x, self.reg_cy[r] - y))
        for r in regs:
            if not (self.reg_owner[r] == owner and self.reg_state[r] == REG_LINE and not self.reg_hero[r]):
                continue
            abilities = KIND_ABILITIES[int(self.reg_kind[r])]
            if slot >= len(abilities) or self.reg_loose[r] or self.reg_cd[r, slot] > 0:
                continue
            a = abilities[slot]
            if a.duration > 0 and self.reg_buff[r] > 0:
                continue
            if a.range and (x is None or y is None or n):
                continue
            extra = {}
            if a.instant:
                self.hit_src = int(self.reg_kind[r])
                extra = self._instant_ability(int(r), a, x, y)
                self.hit_src = HERO
                if isinstance(extra, str):                   # rien à toucher, pas la place : rien n'est dépensé
                    why = extra
                    continue
            self.reg_cd[r, slot] = a.cooldown * float(self.f_cool[r])
            if a.duration > 0:
                self.reg_buff[r] = a.duration
                self.reg_mul[r] = (a.atk, a.taken, a.speed)
                self._mul_dirty = True
            if a.morale:
                self.reg_morale[r] = min(self.reg_max_morale[r], self.reg_morale[r] + a.morale)
            # effet visible de tous (client : animation et son selon la compétence, au milieu du régiment)
            self.emit_fx({"t": "fx", "spell": "ability", "ability": a.id, "owner": owner, "reg": int(r),
                          "x": round(float(self.reg_cx[r])), "y": round(float(self.reg_cy[r])),
                          "atk": a.atk, "taken": a.taken, "speed": a.speed, "morale": a.morale, **extra})
            for rule in self.rules.values():
                rule.cast(int(r), a)
            n += 1
        if why and not n:
            self.notify(owner, f"{a.name} : {why}.")
        return n

    def _front_line(self, r: int) -> tuple[float, float, float, float]:
        """Extrémités (gauche, droite) du premier rang d'un régiment."""
        half = form_extent(int(self.reg_form[r]), int(self.reg_files[r]), int(self.reg_alive[r]),
                           float(self.reg_gap[r]))[0] / 2.0
        cx, cy, f = float(self.reg_cx[r]), float(self.reg_cy[r]), float(self.reg_face[r])
        ox, oy = -math.sin(f) * half, math.cos(f) * half
        return cx - ox, cy - oy, cx + ox, cy + oy

    def _instant_ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        """Partie instantanée d'une compétence de troupe (content/abilities.py) : coup devant la ligne, éventail,
        salve, barricade. Renvoie ce que le client doit dessiner, ou la raison du refus (rien n'est alors dépensé)."""
        if a.rule:                                           # propre à une faction : content/factions/
            return self.rules[a.rule].ability(r, a, x, y)
        owner, cran = int(self.reg_owner[r]), int(self.reg_cran[r])
        cx, cy, f = float(self.reg_cx[r]), float(self.reg_cy[r]), float(self.reg_face[r])
        if a.wall:
            return self._barricade(r, a, x, y)
        power = 1.0 + cran if a.spend else 1.0
        # un régiment entamé frappe moins fort, et ses recherches comptent
        force = power * float(self.reg_alive[r]) / float(self.reg_cap[r]) * self.res_atk[owner, self.reg_kind[r]]
        out = {"cran": cran, "ang": round(f, 2)}
        if a.salvo:
            if not self._salvo(r, a.salvo * power * self.res_atk[owner, self.reg_kind[r]]):
                return "aucun monstre à portée"
        else:
            if a.cone:
                c, s = math.cos(f), math.sin(f)
                ox, oy = cx - CONE_BACK * c, cy - CONE_BACK * s
                hit = self.monsters_in_cone(ox, oy, c, s, a.cone + CONE_BACK, CONE_HALF)
                hit = hit[(self.x[hit] - cx) * c + (self.y[hit] - cy) * s > -SPACING]          # devant les pièces
                out |= {"cone": a.cone, "half": round(CONE_HALF, 2), "back": CONE_BACK}
            else:
                ax, ay, bx, by = self._front_line(r)
                hit = self.monsters_along(ax, ay, bx, by, a.zone)
                out |= {"line": [round(ax), round(ay), round(bx), round(by)], "zone": a.zone}
                t = np.clip(((self.x[hit] - ax) * (bx - ax) + (self.y[hit] - ay) * (by - ay))
                            / max((bx - ax) ** 2 + (by - ay) ** 2, 1e-9), 0.0, 1.0)
                # chacun est repoussé loin du soldat le plus proche (un peu derrière lui : surtout vers l'avant)
                ox = ax + t * (bx - ax) - 30.0 * math.cos(f)
                oy = ay + t * (by - ay) - 30.0 * math.sin(f)
            if not len(hit):
                return "aucun monstre à portée"
            self.hit_units(owner, hit, a.damage * force)
            if a.slow_time:
                self.slow_units(hit, a.slow, a.slow_time)
            if a.knock:
                self.knock_units(ox, oy, hit, a.knock * power)
        if a.spend:
            self.reg_gauge[r], self.reg_cran[r] = 0.0, 0
        return out

    def _salvo(self, r: int, secs: float, only: np.ndarray | None = None) -> bool:
        """Salve : chaque soldat tire UNE fois, l'équivalent de `secs` secondes de ses dégâts. Les tirs se répartissent
        sur les monstres à portée, du plus robuste au plus faible, sans s'acharner sur un mort. Une trentaine de tirs
        au plus, à la demande : boucle. `only` : ne viser que ces monstres. False si personne n'est à portée."""
        k, owner = int(self.reg_kind[r]), int(self.reg_owner[r])
        cx, cy = float(self.reg_cx[r]), float(self.reg_cy[r])
        reach = self.ks[k, REACH] * float(self.f_reach[r])
        if self._tall() and self._on_high(np.array([cx]), np.array([cy]))[0]:
            reach *= HIGH_REACH
        mons = self.monsters_near(cx, cy, reach)
        if only is not None:
            mons = mons[np.isin(mons, only)]
        men = np.flatnonzero(self.alive & (self.team == 0) & (self.reg == r))
        if not len(mons) or not len(men):
            return False
        mons = mons[np.argsort(-self.hp[mons], kind="stable")][:len(men)]
        left, hurt = (self.hp[mons] - self.spell_dmg[mons]) / self.forge.force(owner), np.zeros(len(mons))
        shot = self.ks[k, DPS] * secs * BONUS[k, self.kind[mons]]
        i, marks = 0, []
        for _ in men:
            while i < len(mons) and hurt[i] >= left[i]:
                i += 1
            j = min(i, len(mons) - 1)
            hurt[j] += shot[j]
            marks.append(j)
        self.hit_units(owner, mons, hurt)
        t = mons[marks]
        self._shots.append(np.stack([men, np.round(self.x[t]), np.round(self.y[t])], axis=1))
        self.shot_t[men] = 0.0
        return True

    def _barricade(self, r: int, a, x: float, y: float) -> dict | str:
        """Barricade des ingénieurs : `a.wall` tronçons terminés, en travers de la direction régiment -> point visé
        (ramené à la portée). Un tronçon qui tombe sur un obstacle ou un bâtiment est sauté."""
        owner = int(self.reg_owner[r])
        dx, dy = x - float(self.reg_cx[r]), y - float(self.reg_cy[r])
        d = math.hypot(dx, dy)
        ang = math.atan2(dy, dx) if d > 1.0 else float(self.reg_face[r])
        d = min(d, a.range)
        x, y = float(self.reg_cx[r]) + d * math.cos(ang), float(self.reg_cy[r]) + d * math.sin(ang)
        ux, uy = -math.sin(ang), math.cos(ang)
        rad = BUILDINGS[BARRICADE].radius
        new = 0
        for i in range(a.wall):
            k = (i - (a.wall - 1) / 2.0) * 2 * rad
            px, py = x + ux * k, y + uy * k
            if not (rad <= px <= self.w - rad and rad <= py <= self.h - rad) \
                    or self.blocked[int(px // CELL), int(py // CELL)] \
                    or math.hypot(px - self.bx, py - self.by) < BASE_R + rad:
                continue
            used = np.flatnonzero(self.b_type >= 0)
            need = np.array([BUILDINGS[t].radius for t in self.b_type[used]]) + rad - 1.0
            if (np.hypot(self.b_x[used] - px, self.b_y[used] - py) < need).any():
                continue
            b = self._add_building(BARRICADE, owner, px, py, done=True)
            if b < 0:
                break
            self.b_ang[b] = ang + math.pi / 2
            self.b_life[b] = BUILDINGS[BARRICADE].life
            new += 1
        return {"wall": [round(x), round(y)], "ang": round(ang, 2)} if new else "pas la place ici"

    def _update_factions(self, dt: float) -> None:
        """Règles de faction (content/factions/) : jauges, crans, et facteurs `f_*` de chaque régiment pour ce pas."""
        for f in F_FACTORS:
            getattr(self, "f_" + f)[:] = 1.0
        for rule in self.rules.values():
            rule.update(dt)
        if self.aids:
            self._apply_aids(dt)
        k = self.reg_kind
        self.reg_cran = (self.reg_gauge[:, None] + 1e-9 >= GAUGE_AT[k]).sum(axis=1)
        if (KIND_GAUGE[k] >= 0).any():
            for f, table in GAUGE_MULT.items():
                getattr(self, "f_" + f)[:] *= table[k, self.reg_cran]
        self.aug.factors()
        self.relics.factors()
        if self.forge.any:
            self.f_morale *= self.forge.morale[self.reg_owner]
        self._update_levels()
        for owner, h in enumerate(self.heroes):
            if h.mechanic is not None:
                h.mechanic.on_factors(self, owner)
        self.f_atk[self.reg_waver > 0] *= WAVER_ATK
        self.f_taken[self.reg_waver > 0] *= WAVER_TAKEN
        self._f_on = any((getattr(self, "f_" + f) != 1.0).any() for f in F_FACTORS)

    def _update_levels(self) -> None:
        """Niveaux des régiments (content/veterans.py) et leurs bonus ; annonce au joueur une montée."""
        if self.phase == PHASE_WAVE and self.tick % (2 * TICK_RATE) == 0:
            foe = np.flatnonzero(self.alive & (self.team == 1))
            for r in np.flatnonzero((self.reg_state == REG_LINE) & ~self.reg_hero & ~self.reg_met):
                near = np.hypot(self.x[foe] - self.reg_cx[r], self.y[foe] - self.reg_cy[r]) < ENGAGED_R
                self.reg_met[r] = near.any()
        lvl = vet.level(self.reg_xp)
        for r in np.flatnonzero((lvl > self.reg_lvl) & (self.reg_state == REG_LINE)):
            self.private_out.append((int(self.reg_owner[r]), {
                "t": "level", "reg": int(r), "kind": MIXED if self.reg_mixed[r] else int(self.reg_kind[r]),
                "level": int(lvl[r])}))
        self.reg_lvl = lvl
        up = lvl - 1
        if up.any():
            self.f_atk *= 1 + vet.ATK * up
            self.f_taken *= 1 - vet.TAKEN * up
            self.f_morale *= 1 - vet.MORALE * up

    def join_xp(self, r: int) -> None:
        """Un nouveau venu sans expérience rejoint un régiment de `reg_alive` soldats : elle se dilue."""
        self.reg_xp[r] *= self.reg_alive[r] / (self.reg_alive[r] + 1)

    def aid_reg(self, r: int, key: str, secs: float, atk: float = 1.0, taken: float = 1.0, speed: float = 1.0) -> None:
        """Effet temporaire reçu d'un AUTRE régiment (discours, ordre partagé), en plus de sa propre compétence.
        Deux fois la même `key` : le nouveau remplace l'ancien, sans cumul."""
        self.aids[r, key] = [secs, atk, taken, speed]

    def _apply_aids(self, dt: float) -> None:
        for k, v in list(self.aids.items()):
            v[0] -= dt
            if v[0] <= 0 or self.reg_state[k[0]] != REG_LINE:
                del self.aids[k]
                continue
            self.f_atk[k[0]] *= v[1]
            self.f_taken[k[0]] *= v[2]
            self.f_speed[k[0]] *= v[3]

    def _fire_factor(self, ranged: np.ndarray) -> np.ndarray | None:
        """Par unité : cadence de tir des soldats `ranged` (réduite ou nulle quand leur régiment MARCHE, selon le type ;
        règles de faction : munitions…). None = tout le monde tire à pleine cadence."""
        r = self.reg[ranged]
        f = np.where(self.reg_moving[r], MARCH_FIRE[self.kind[ranged]], 1.0) * self.f_fire[r]
        f[SETTLE[self.kind[ranged]] > self.reg_idle[r]] = 0.0        # arme lourde pas encore en place
        if (f == 1.0).all():
            return None
        out = np.ones(CAP)
        out[ranged] = f
        return out

    def gauges_state(self) -> dict:
        """Jauges de faction, visibles de tous : {id de régiment: [valeur, numéro de jauge]} (détail : hello.gauges)."""
        shown = (KIND_GAUGE[self.reg_kind] >= 0) & (self.reg_state == REG_LINE) & ~self.reg_hero & (self.reg_alive > 0)
        return {int(r): [round(float(self.reg_gauge[r]), 1), int(KIND_GAUGE[self.reg_kind[r]])]
                for r in np.flatnonzero(shown)}

    def _update_regen(self, dt: float) -> None:
        """Régénération des régiments sous un cri de ralliement : chaque soldat regagne `reg_regen` de ses PV max par
        seconde tant qu'il en reste. Ne coûte rien sans régénération en cours."""
        active = self.reg_regen_t > 0
        if not active.any():
            return
        sold = np.flatnonzero(self.alive & (self.team == 0) & (self.reg >= 0))
        regs = self.reg[sold]
        keep = active[regs] & ~self.reg_hero[regs]
        sold, regs = sold[keep], regs[keep]
        top = self.ks[self.kind[sold], HP]
        step = np.minimum(dt, self.reg_regen_t)                   # le dernier pas ne soigne que le temps qui reste
        by = self.reg_healer[regs]
        sc.healed(self, sold, self.reg_regen[regs] * step[regs] * top, by[:, 0], by[:, 1])
        self.reg_regen_t[active] = np.maximum(self.reg_regen_t[active] - dt, 0.0)
        done = self.reg_regen_t < 1e-6
        self.reg_regen_t[done] = 0.0
        self.reg_regen[done] = 0.0

    def _update_abilities(self, dt: float) -> None:
        """Recharges, fin des effets, et report des multiplicateurs de chaque régiment sur ses soldats (les héros ont
        les leurs, voir _apply_hero_stats). Ne coûte rien tant qu'aucun effet n'est en cours."""
        np.maximum(self.reg_cd - dt, 0.0, out=self.reg_cd)
        active = self.reg_buff > 0
        if not (active.any() or self._mul_dirty):
            return
        self.reg_buff[active] -= dt
        ended = active & (self.reg_buff <= 0)
        self.reg_buff[ended] = 0.0
        self.reg_mul[ended] = 1.0
        sold = np.flatnonzero(self.alive & (self.team == 0))
        regs = self.reg[sold]
        keep = ~self.reg_hero[regs]
        sold, regs = sold[keep], regs[keep]
        self.u_atk[sold], self.u_taken[sold], self.u_speed[sold] = (self.reg_mul[regs, 0], self.reg_mul[regs, 1],
                                                                    self.reg_mul[regs, 2])
        self._mul_dirty = bool((self.reg_buff > 0).any())

    def _abilities_state(self, owner: int) -> dict:
        """Recharges et effet en cours de MES régiments (JSON) : {id de régiment: [recharges x4, effet restant]}."""
        out = {}
        for r in np.flatnonzero((self.reg_owner == owner) & (self.reg_state != REG_EMPTY) & ~self.reg_hero):
            cd, buff = self.reg_cd[r], float(self.reg_buff[r])
            if cd.any() or buff > 0:
                out[int(r)] = [round(float(c), 1) for c in cd] + [round(buff, 1)]
        return out

    def learn_talent(self, owner: int, node_id: str) -> bool:
        """Le joueur dépense un point de talent de son héros (étape H5). Refusé hors partie (salon, fin) ou si le
        talent n'est pas achetable (Hero.can_learn). Les PV max gagnés s'ajoutent aussi aux PV actuels."""
        if self.phase not in (PHASE_PAUSE, PHASE_WAVE) or not 0 <= owner < OWNERS:
            return False
        h = self.heroes[owner]
        before = h.hp_max
        if not h.learn(node_id):
            return False
        self._apply_hero_stats(owner, hp_gain=max(0.0, h.hp_max - before))
        return True

    def _hero_units(self) -> np.ndarray:
        """Unité (indice) du héros vivant de chaque commandant, -1 s'il est mort."""
        out = np.full(OWNERS, -1, dtype=np.int64)
        idx = np.flatnonzero(self.alive & (self.kind == HERO))
        out[self.reg_owner[self.reg[idx]]] = idx
        return out

    def _hero_down(self, r: int) -> None:
        """Le héros de la place r vient de mourir : son régiment reste (REG_REFORM, 0 vivant) jusqu'à la
        réapparition."""
        owner = int(self.reg_owner[r])
        self.reg_state[r] = REG_REFORM
        self.reg_moving[r] = False
        self.reg_path[r] = []
        self.reg_queue[r] = []
        self.hero_respawn[owner] = hero_respawn_delay(self.wave) * self.aug.respawn(owner)
        self.hero_flee[owner] = False
        if (mech := self.heroes[owner].mechanic) is not None:
            mech.on_death(self, owner)

    def _revive_heroes(self) -> None:
        """Fin de vague (ou de partie) : les héros morts réapparaissent tout de suite au QG."""
        for owner in range(OWNERS):
            if self.reg_state[self.hero_reg[owner]] == REG_REFORM:
                self._place_hero(owner)

    def _update_heroes(self, dt: float) -> None:
        """Réapparition des héros morts quand leur délai est écoulé ; soin près du QG des héros vivants."""
        for owner in range(OWNERS):                          # 4 héros au plus : boucle Python acceptable
            if self.reg_state[self.hero_reg[owner]] == REG_REFORM:
                self.hero_respawn[owner] -= dt
                if self.hero_respawn[owner] <= 0:
                    self._place_hero(owner)
        for owner, u in enumerate(self._hero_units()):
            if (mech := self.heroes[owner].mechanic) is not None:
                mech.on_tick(self, owner, dt, u >= 0)
            if u < 0:
                continue
            h = self.heroes[owner]
            top = h.hp_max
            regen = h.stat(Stat.HP_REGEN)                    # régénération permanente (stat du héros)...
            if math.hypot(self.x[u] - self.bx, self.y[u] - self.by) < HERO_REGEN_R:
                regen += HERO_REGEN * top                    # ... plus le soin près du QG
            self.hp[u] = min(top, self.hp[u] + regen * dt)

    def _update_hero_ai(self) -> None:
        """Héros d'un commandant IA : prudent. Il se tient AI_HERO_BACK px derrière le milieu des régiments en ligne de
        son commandant (côté QG) ; sous AI_HERO_FLEE de ses PV il rentre au QG (zone de soin) et y reste jusqu'à
        AI_HERO_HEALED. Rien d'autre (pas de sorts)."""
        units = self._hero_units()
        for owner in range(OWNERS):
            r, u = int(self.hero_reg[owner]), int(units[owner])
            if owner in self.humans or u < 0 or self.reg_state[r] != REG_LINE:
                continue
            frac = self.hp[u] / self.heroes[owner].hp_max
            if frac < AI_HERO_FLEE:
                self.hero_flee[owner] = True
            elif frac >= AI_HERO_HEALED:
                self.hero_flee[owner] = False
            tx, ty, face = hero_spawn(owner, self.map)
            if not self.hero_flee[owner]:
                d_hq = np.hypot(self.reg_cx - self.bx, self.reg_cy - self.by)
                front = np.flatnonzero((self.reg_owner == owner) & (self.reg_state == REG_LINE) & ~self.reg_hero
                                       & (self.reg_alive > 0) & (d_hq > GUARD_R + 100)   # ni la garde du QG...
                                       & (self.reg_reserve != POST_HIGH))                # ... ni celle d'un plateau
                if len(front):
                    mx, my = float(self.reg_cx[front].mean()), float(self.reg_cy[front].mean())
                    d = math.hypot(mx - self.bx, my - self.by)
                    mech = self.heroes[owner].mechanic
                    back = mech.ai_back if mech is not None and mech.ai_back is not None else AI_HERO_BACK
                    if d > back + HERO_SPAWN_R:
                        ux, uy = (mx - self.bx) / d, (my - self.by) / d
                        tx, ty, face = mx - ux * back, my - uy * back, math.atan2(uy, ux)
                shaky = np.flatnonzero(self.reg_waver > 0)                 # un régiment chancelle : il y court
                if len(shaky):
                    d = np.hypot(self.reg_cx[shaky] - self.x[u], self.reg_cy[shaky] - self.y[u])
                    k = int(np.argmin(d))
                    if d[k] <= AI_RESCUE_R:
                        q = shaky[k]
                        back = math.atan2(self.by - self.reg_cy[q], self.bx - self.reg_cx[q])
                        tx, ty = self.reg_cx[q] + 80 * math.cos(back), self.reg_cy[q] + 80 * math.sin(back)
            if math.hypot(tx - self.reg_tx[r], ty - self.reg_ty[r]) > AI_HERO_MOVE:
                self._send(r, tx, ty, face, 1)
                self._set_home([r])
            self._hero_ai_spells(owner, u)

    def _hero_ai_spells(self, owner: int, u: int) -> None:
        """Sorts du héros IA (étape H4), règles simples : zone autour de lui s'il est entouré, ralliement si un de ses
        régiments proches flanche, frappe de zone sur un gros groupe à portée. Il ne saute pas (bond : joueurs)."""
        h = self.heroes[owner]
        if h.mechanic is not None and h.mechanic.ai_cast is not None:
            h.mechanic.ai_cast(self, owner, u)
            return
        mons = np.flatnonzero(self.alive & (self.team == 1))
        if not len(mons):
            return
        d = np.hypot(self.x[mons] - self.x[u], self.y[mons] - self.y[u])
        for slot, sp in enumerate(h.spells):
            if not h.can_cast(slot):
                continue
            hits = [e for e in sp.effects if isinstance(e, Damage)]
            if sp.target == "none" and hits and (d <= sp.radius).sum() >= AI_HERO_WHIRL:
                self.cast(owner, slot)
            elif sp.target == "none" and any(isinstance(e, Rally) for e in sp.effects):
                near = ((self.reg_owner == owner) & (self.reg_state == REG_LINE) & ~self.reg_hero
                        & (np.hypot(self.reg_cx - self.x[u], self.reg_cy - self.y[u]) <= sp.radius))
                if (self.reg_morale[near] < 50).any():
                    self.cast(owner, slot)
            elif sp.target == "point" and hits and not any(isinstance(e, Dash) for e in sp.effects):
                inr = mons[d <= sp.range]
                if len(inr) >= AI_HERO_SMITE:
                    c = inr[np.argmin(d[d <= sp.range])]             # le plus proche : la tête de la vague
                    if (np.hypot(self.x[inr] - self.x[c], self.y[inr] - self.y[c]) <= sp.radius).sum() >= AI_HERO_SMITE:
                        self.cast(owner, slot, float(self.x[c]), float(self.y[c]))

    def _post_kind(self, r: int) -> int:
        """Type voulu au poste de ce régiment IA : le sien, sauf s'il y remplace un type pas encore débloqué."""
        return int(self.reg_want[r] if self.reg_want[r] >= 0 else self.reg_kind[r])

    def _free_regiment(self, r: int) -> None:
        """Le régiment disparaît : sa place redevient libre (ses soldats doivent déjà avoir quitté le terrain).

        Pour l'IA : si un régiment bouchait sa brèche, il garde ce poste pour de bon et c'est SON ancien poste qui
        devient vacant ; sinon c'est le poste du disparu. Un régiment IA neuf ira occuper un poste vacant."""
        owner = int(self.reg_owner[r])
        post = (float(self.home_x[r]), float(self.home_y[r]), float(self.home_face[r]), int(self.home_files[r]),
                self._post_kind(r), int(self.reg_reserve[r]))
        for c in np.flatnonzero(self.reg_cover == r):
            post = (float(self.home_x[c]), float(self.home_y[c]), float(self.home_face[c]),
                    int(self.home_files[c]), self._post_kind(c), int(self.reg_reserve[c]))
            owner = int(self.reg_owner[c])
            self.home_x[c], self.home_y[c] = self.home_x[r], self.home_y[r]
            self.home_face[c], self.home_files[c] = self.home_face[r], self.home_files[r]
            self.reg_reserve[c] = self.reg_reserve[r]        # il hérite du poste : de la ligne (ou de réserve)
            self.reg_want[c] = self._post_kind(r)
        self.regs_lost += 1
        if owner not in self.humans and post[5] == POST_HIGH:
            self.high_lost[owner] = self.wave                # plateau perdu : on n'y renvoie personne de la vague
        elif owner not in self.humans:
            self.vacant[owner].append(post)
            self.vacant[owner].sort(key=lambda p: p[5])      # la ligne d'abord, la réserve ensuite
        self.reg_reserve[r] = False
        self.reg_want[r] = -1
        self._refund_todo(r)
        self.b_reg[self.b_reg == r] = -1
        self.reg_state[r] = REG_EMPTY
        self.reg_alive[r] = self.reg_pool[r] = 0
        self.reg_moving[r] = False
        self.reg_path[r] = []
        self.reg_queue[r] = []
        self.reg_hold[r] = False
        self.reg_cover[r] = -1
        self.support.to[r] = -1
        self.reg_cover[self.reg_cover == r] = -1

    def _slot_pos(self, r: int, s):
        """Place s d'un régiment au complet (soldats posés d'un coup : armée de départ)."""
        f = self.reg_face[r]
        lx, ly = (float(v) for v in slot_offsets(self.reg_form[r], self.reg_files[r], self.reg_cap[r], s,
                                                   float(self.reg_gap[r])))
        c, si = math.cos(f), math.sin(f)
        return self.reg_cx[r] + lx * c - ly * si, self.reg_cy[r] + lx * si + ly * c

    def _spawn(self, team, kind, x, y, reg=-1, slot=0) -> int:
        free = np.flatnonzero(~self.alive)
        if len(free) == 0:
            return -1
        i = int(free[0])
        self.alive[i] = True
        self.spawned[i] = True
        self.team[i] = team
        self.kind[i] = kind
        self.x[i], self.y[i] = x, y
        self.vx[i] = self.vy[i] = 0.0
        self.hp[i] = self.ks[kind, HP]
        self.u_atk[i] = self.u_taken[i] = self.u_speed[i] = 1.0
        self.u_leech[i] = 0.0
        self.u_fly[i] = self.u_air[i] = self.u_mute[i] = self.u_safe[i] = False
        self.u_reach[i] = self.slow_t[i] = self.ice_t[i] = self.burn_t[i] = self.kb_t[i] = self.vuln_t[i] = 0.0
        self.taunt_t[i] = 0.0
        self.mark_t[i] = 0.0
        self.slow[i] = self.slow_m[i] = 1.0
        self.reg[i] = reg
        self.w_owner[i] = self.v_goal[i] = -1
        self.slot[i] = slot
        self.anim[i] = ANIM_IDLE
        self.m_angry[i] = 0.0
        self.nests.guard[i] = -1
        self.champions.reset(i)
        self.mobs.reset(i)
        self.raiders.reset(i)
        self.dark.reset(i)
        return i

    def _spawn_monsters(self, n: int, special: list[int] | None = None, spawn: int | None = None) -> None:
        """Lâche n monstres de la horde sans fin (MONSTER_WEIGHTS) ou, si `special` est donné, exactement ces types, à
        l'arrivée `spawn` (au hasard, surtout la principale, si elle n'est pas donnée)."""
        free = np.flatnonzero(~self.alive)[:len(special) if special else n]
        if len(free) == 0:
            return
        k = len(free)
        kinds = np.array(special[:k]) if special else RAT + self.rng.choice(4, size=k, p=MONSTER_WEIGHTS)
        # Par paquets : une « bouffée » de la horde sort d'un des points d'arrivée de la carte (classique : les trois
        # couloirs du bord droit)
        si = spawn
        if si is None:
            si = int(self.rng.integers(0, len(self.map.spawns)))
            if self.focus >= 0 and self.focus_rng.random() < WAVE_FOCUS:   # la vague attaque surtout un côté
                si = self.focus
        sx, sy, sdx, sdy = self.map.spawns[si]
        starts = self.spawn_paths[si]
        if starts:   # chacun prend un des chemins qui partent de cette arrivée, à son propre écart latéral
            self.m_seg[free] = np.array(self.path_first)[self.rng.choice(starts, size=k)]
            self.m_lane[free] = self.rng.uniform(-PATH_LANE, PATH_LANE, k)
        else:
            self.m_seg[free] = -1
        self.m_angry[free] = 0.0
        self.nests.guard[free] = -1
        self.champions.reset(free)
        self.mobs.reset(free)
        self.raiders.reset(free)
        self.dark.reset(free)
        # Numéro d'un mort réutilisé : ni gel, ni ralenti, ni brûlure, ni projection en héritage
        self.slow[free] = self.slow_m[free] = 1.0
        self.slow_t[free] = self.ice_t[free] = self.burn_t[free] = self.kb_t[free] = self.vuln_t[free] = 0.0
        self.taunt_t[free] = 0.0
        self.mark_t[free] = 0.0
        self.alive[free] = True
        self.spawned[free] = True
        self.team[free] = 1
        self.kind[free] = kinds
        self.x[free] = np.clip(sx - self.rng.uniform(-sdx, sdx, k), 10, self.w - 10)
        off = self.rng.normal(0, sdy, k)
        if self.has_high:                                 # zone vérifiée par maps.py : jamais dans une falaise
            off = np.clip(off, -2 * sdy, 2 * sdy)
        self.y[free] = np.clip(sy + off, 10, self.h - 10)
        self.vx[free] = self.vy[free] = 0.0
        self.hp[free] = self.ks[kinds, HP]
        self.u_atk[free] = self.u_taken[free] = self.u_speed[free] = 1.0
        self.u_safe[free] = self.u_air[free] = self.u_fly[free] = False
        self.reg[free] = -1
        self.anim[free] = ANIM_WALK
        self.dark.arrive(free[kinds == dk.KNIGHT])

    # ------------------------------------------------------------------ joueurs et ordres
    def claim_commander(self, name: str, faction: str | None = None, hero: str | None = None,
                        want: int | None = None) -> int | None:
        """Un joueur prend un commandant libre : la couleur `want` si elle est donnée (None si elle est déjà prise),
        sinon de préférence un de la faction voulue, sinon le premier libre. Il passe à cette faction si les choix sont
        encore ouverts (voir set_faction)."""
        free = [o for o in range(OWNERS) if o not in self.humans and want in (None, o)]
        same = [o for o in free if self.faction[o] == faction]
        for owner in (same or free)[:1]:
            if owner not in self.humans:
                self.humans[owner] = name
                self.reg_cover[self.reg_owner == owner] = -1      # l'IA lâche ce commandant tout de suite
                self.reg_reserve[(self.reg_owner == owner) & (self.reg_reserve == POST_HIGH)] = POST_LINE
                if self.picks_open():                             # en cours de partie, on prend ce que l'IA avait
                    if faction in FACTIONS:
                        self.set_faction(owner, faction)
                    if hero in HEROES:
                        self.set_hero(owner, hero)
                return owner
        return None

    def move_commander(self, owner: int, to: int) -> bool:
        """Au salon : un joueur change de couleur (donc de place autour du QG) avec sa faction et son héros ; l'IA qui
        tenait la place prend l'ancienne, avec la faction qu'elle avait."""
        if self.phase != PHASE_LOBBY or owner not in self.humans or not 0 <= to < OWNERS or to in self.humans:
            return False
        self.humans[to] = self.humans.pop(owner)
        self.faction[owner], self.faction[to] = self.faction[to], self.faction[owner]
        self.hero_pick[owner], self.hero_pick[to] = DEFAULT_HERO, self.hero_pick[owner]
        self.s = replace(self.s, factions=tuple(self.faction))
        self.restart()
        return True

    def release_commander(self, owner: int) -> None:
        self.humans.pop(owner, None)
        if self.phase == PHASE_LOBBY:                  # au salon, un siège libéré rend un héros ordinaire à l'IA
            self.hero_pick[owner] = DEFAULT_HERO
            self.heroes[owner] = Hero(owner, HEROES[DEFAULT_HERO])
            self._apply_hero_stats(owner)
        mine = np.flatnonzero(self.reg_owner == owner)
        self._set_home(mine)                                     # l'IA garde les positions laissées par le joueur
        self._ai_sort_sites(owner)
        for p in self.high_posts[owner]:                         # garnison : ceux qui sont encore en haut, sinon...
            self.reg_reserve[mine[np.hypot(self.home_x[mine] - p[0], self.home_y[mine] - p[1]) <= 1.0]] = POST_HIGH
            self.high_lost[owner] = self.wave                    # ... rachetée à la vague suivante

    def picks_open(self) -> bool:
        """Faction, héros et carte ne se choisissent qu'au salon (sans salon : avant la 1re vague)."""
        return self.phase == PHASE_LOBBY or (not self.s.lobby and self.phase == PHASE_PAUSE and self.wave == 0)

    def start_game(self, owner: int) -> bool:
        """Un joueur assis lance la partie depuis le salon."""
        if self.phase != PHASE_LOBBY or owner not in self.humans:
            return False
        self.phase, self.timer = PHASE_PAUSE, FIRST_PAUSE
        self.empty_t = 0.0
        return True

    def stop_game(self, owner: int) -> bool:
        """Un joueur assis arrête la partie (en cours ou terminée) : retour au salon, tout est remis à zéro ; les
        joueurs gardent leur commandant, leur faction et leur héros."""
        if self.phase == PHASE_LOBBY or owner not in self.humans:
            return False
        self.restart()
        return True

    def restart_game(self, owner: int) -> bool:
        """Un joueur assis recommence tout de suite une partie neuve (mêmes joueurs, faction, héros et carte)."""
        if self.phase == PHASE_LOBBY or owner not in self.humans:
            return False
        self.restart()
        return self.phase != PHASE_LOBBY or self.start_game(owner)

    def continue_game(self, owner: int) -> bool:
        """Un joueur assis continue une partie GAGNÉE : armées, bâtiments, or, cartes et reliques restent, le château
        est réparé, et les vagues reprennent de plus en plus fortes (content/endless.py)."""
        if self.phase != PHASE_WON or owner not in self.humans:
            return False
        self.endless, self.long_pause = True, el.PAUSE
        self.base_hp = self.base_hp_max
        self._rest()
        return True

    @property
    def mob_hp(self) -> float:
        """x PV des monstres : réglage de la partie et force des vagues continuées."""
        return self.s.monster_hp * self.grown[0]

    @property
    def mob_dps(self) -> float:
        return self.s.monster_dps * self.grown[1]

    def sortie(self, owner: int) -> float:
        """x temps de sortie d'un régiment : carte « Levée rapide », Intendance de la forge."""
        return self.aug.reg_time(owner) * float(self.forge.reg_time[owner])

    def _grow(self) -> None:
        """Début d'une vague continuée : tous les monstres deviennent plus forts, ceux déjà sur la carte compris."""
        new = el.growth(self.wave, self.s.waves)
        hp, dps = new[0] / self.grown[0], new[1] / self.grown[1]
        self.grown = new
        self.ks[IS_MONSTER, HP] *= hp
        self.ks[IS_MONSTER, DPS] *= dps
        self.hp[self._foes() & IS_MONSTER[self.kind]] *= hp
        self.champions.top *= hp

    def _rest(self) -> None:
        """Pause avant la vague suivante : elle est tirée et annoncée, les nids naissent, les cartes s'ouvrent."""
        self.phase, self.timer = PHASE_PAUSE, max(self.long_pause, WAVE_PAUSE + self.aug.pause_bonus())
        self._pick_focus()
        self.aug.wave_end()
        self.nests.wave_end(self.wave)
        if self.aug.open_after(self.wave):
            self.aug.open()
            if self.aug.waiting():
                self.timer = max(self.timer, ag.DRAFT_PAUSE)
        self.pause_total = self.timer

    def players(self) -> list[str | None]:
        return [self.humans.get(o) for o in range(OWNERS)]

    def order_line(self, owner: int, regs: list[int], ax: float, ay: float, bx: float, by: float,
                   queue: bool = False) -> list[int]:
        """Ordre de ligne (voir `_order_line`). `queue` (Maj + clic droit) : les régiments déjà en marche gardent leur
        objectif, le nouveau s'ajoute à leur file (MAX_QUEUE), pris à l'arrivée ; les autres obéissent de suite."""
        n_reg = len(self.reg_state)
        held = {}
        if queue:
            full = {r for r in regs if 0 <= r < n_reg and len(self.reg_queue[r]) >= MAX_QUEUE}
            regs = [r for r in regs if r not in full]           # file pleine : l'ordre en trop est ignoré
            for r in dict.fromkeys(regs):
                if (0 <= r < n_reg and self.reg_owner[r] == owner and self.reg_state[r] == REG_LINE
                        and self.reg_moving[r]):
                    held[r] = (float(self.reg_tx[r]), float(self.reg_ty[r]), float(self.reg_tface[r]),
                               int(self.reg_tfiles[r]), list(self.reg_path[r]), float(self.reg_best[r]),
                               bool(self.reg_shut[r]), bool(self.reg_climb[r]))
        done = self._order_line(owner, regs, ax, ay, bx, by)
        for r in done:
            self.reg_hold[r] = False
            if r in held:                              # le nouvel objectif va en file, l'ancien est rétabli
                self.reg_queue[r].append((float(self.reg_tx[r]), float(self.reg_ty[r]), float(self.reg_tface[r]),
                                          int(self.reg_tfiles[r])))
                (self.reg_tx[r], self.reg_ty[r], self.reg_tface[r], self.reg_tfiles[r],
                 self.reg_path[r], self.reg_best[r], self.reg_shut[r], self.reg_climb[r]) = held[r]
                self.reg_moving[r] = True
            else:
                self.reg_queue[r] = []
                self._ordered(r)
        return done

    def order_raid(self, owner: int, regs: list[int], nest: int) -> list[int]:
        """Attaquer un nid ou un reliquaire : chaque régiment se poste à sa portée, face à lui (Nests.raid_spots).
        Renvoie les régiments obéissants."""
        n = next((n for n in self.nests.camps() if n.id == nest), None)
        ok = [r for r in dict.fromkeys(regs) if 0 <= r < len(self.reg_state) and self.reg_owner[r] == owner
              and self.reg_state[r] == REG_LINE and self.reg_alive[r] > 0]
        if n is None or not ok:
            return []
        for r, (x, y, face) in zip(ok, self.nests.raid_spots(n, ok), strict=True):
            self.reg_hold[r] = False
            self.reg_queue[r] = []
            self._send(r, x, y, face, int(self.reg_files[r]))
        self._set_home(ok)
        self.reg_cover[ok] = -1
        return ok

    def order_harass(self, owner: int, regs: list[int], x: float, y: float) -> list[int]:
        """« Harceler » (tireurs montés des steppes) : tourner autour de (x, y) jusqu'au prochain ordre, voir
        content/factions/steppes.py. Renvoie les régiments obéissants."""
        return self.rules["steppes"].harass(owner, regs, x, y)

    def _ordered(self, r: int) -> None:
        for rule in self.rules.values():
            rule.ordered(r)

    def order_stop(self, owner: int, regs: list[int], hold: bool = False) -> list[int]:
        """« Arrêter » : les régiments en ligne s'immobilisent là où ils sont (marche et file d'ordres abandonnées,
        orientation et largeur gardées). `hold` = « Tenir position » : en plus, ils ne reculent plus d'eux-mêmes
        (tir parthe des steppes) jusqu'au prochain ordre. Renvoie les régiments obéissants."""
        done = []
        for r in dict.fromkeys(regs):
            if not (0 <= r < len(self.reg_state)) or self.reg_owner[r] != owner or self.reg_state[r] != REG_LINE:
                continue
            self.reg_tx[r], self.reg_ty[r] = self.reg_cx[r], self.reg_cy[r]
            self.reg_tface[r], self.reg_tfiles[r] = self.reg_face[r], self.reg_files[r]
            self.reg_moving[r] = False
            self.reg_path[r] = []
            self.reg_queue[r] = []
            self.reg_wait[r], self.reg_best[r], self.reg_ghost[r] = 0.0, np.inf, False
            self.reg_hold[r] = hold
            self._ordered(r)
            done.append(r)
        if done:
            self._set_home(done)
            self.reg_cover[done] = -1
        return done

    def _order_line(self, owner: int, regs: list[int], ax: float, ay: float, bx: float, by: float) -> list[int]:
        """Ordre « à la Total War » : le segment A -> B trace le PREMIER RANG de la ligne voulue.

        Les régiments choisis se partagent le segment de gauche à droite (dans l'ordre où ils sont déjà, pour qu'ils
        ne se croisent pas) et font face perpendiculairement, du côté « avant » du tracé : tracer de gauche à droite
        fait face vers le haut de l'écran. Un simple clic (segment très court) garde la largeur actuelle et fait
        face dans la direction du déplacement. Renvoie les régiments effectivement commandés.
        """
        n_reg = len(self.reg_state)
        ok = [r for r in dict.fromkeys(regs)
              if 0 <= r < n_reg and self.reg_owner[r] == owner and self.reg_state[r] == REG_LINE]
        if not ok:
            return []
        ax, bx = float(np.clip(ax, 0, self.w)), float(np.clip(bx, 0, self.w))
        ay, by = float(np.clip(ay, 0, self.h)), float(np.clip(by, 0, self.h))
        # Héros (un homme seul) : il ne prend pas de part de la ligne ; il va au milieu du tracé (au point cliqué),
        # un peu en arrière si des régiments forment la ligne devant lui
        heroes = [r for r in ok if self.reg_hero[r]]
        ok = [r for r in ok if not self.reg_hero[r]]
        for r in heroes:
            hx, hy = (ax + bx) / 2, (ay + by) / 2
            if math.hypot(bx - ax, by - ay) >= 30:
                face = math.atan2(-(bx - ax), by - ay)       # même avant que la ligne tracée
                if ok:
                    hx, hy = hx - math.cos(face) * HERO_BEHIND, hy - math.sin(face) * HERO_BEHIND
            else:
                dx, dy = hx - self.reg_cx[r], hy - self.reg_cy[r]
                face = math.atan2(dy, dx) if math.hypot(dx, dy) > 1 else float(self.reg_face[r])
            self._send(r, float(np.clip(hx, 0, self.w)), float(np.clip(hy, 0, self.h)), face, 1)
        self._set_home(heroes)
        if not ok:
            return heroes
        gap = 12.0
        ux, uy = bx - ax, by - ay
        length = math.hypot(ux, uy)
        if length < 30:
            # Clic : la ligne se forme centrée sur le point, face à la direction de marche du groupe
            mx = float(np.mean(self.reg_cx[ok]))
            my = float(np.mean(self.reg_cy[ok]))
            face = math.atan2(ay - my, ax - mx) if math.hypot(ax - mx, ay - my) > 1 else float(self.reg_face[ok[0]])
            ux, uy = -math.sin(face), math.cos(face)        # axe de la ligne = perpendiculaire à la face
            # chacun garde sa largeur ; sa part de la ligne = l'encombrement de sa formation
            widths = {r: form_extent(int(self.reg_form[r]), int(self.reg_files[r]),
                                     int(self.reg_alive[r]) or int(self.reg_cap[r]), float(self.reg_gap[r]))[0]
                      for r in ok}
            total = sum(widths.values()) + gap * (len(ok) - 1)
            ax, ay = ax - ux * total / 2, ay - uy * total / 2
        else:
            ux, uy = ux / length, uy / length
            face = math.atan2(-ux, uy)       # avant = (uy, -ux) : tracé gauche -> droite = face vers le haut
            each = max(0.0, (length - gap * (len(ok) - 1)) / len(ok))
            widths = dict.fromkeys(ok, each)
        # Ordre le long de la ligne : celui qui est déjà le plus « à gauche » prend la place de gauche
        ok.sort(key=lambda r: (self.reg_cx[r] - ax) * ux + (self.reg_cy[r] - ay) * uy)
        pos = 0.0
        for r in ok:
            wd = widths[r]
            files = (int(self.reg_files[r]) if length < 30      # clic : on garde sa largeur
                     else int(np.clip(round(wd / self.reg_gap[r]) + 1, 4, max(4, int(self.reg_cap[r])))))
            mid = pos + wd / 2
            tx, ty = self._off_cliff(float(np.clip(ax + ux * mid, 0, self.w)), float(np.clip(ay + uy * mid, 0, self.h)))
            post = self.ramparts.garrison(tx, ty, face if length >= 30 else None, files, int(self.reg_alive[r]),
                                          float(self.reg_gap[r]), length < 30 and len(ok) == 1) \
                if self.reg_form[r] == LINE else None        # sur une muraille : il s'y range, face au dehors
            self.reg_tx[r], self.reg_ty[r], self.reg_tface[r], self.reg_tfiles[r] = post or (tx, ty, face, files)
            self.reg_moving[r] = True
            self._plan_path(r)
            pos += wd + gap
        self._set_home(ok)                 # le dernier ordre devient le poste (si l'IA reprend ce commandant)
        self.reg_cover[ok] = -1
        return ok + heroes

    def counts(self) -> tuple[int, int]:
        a = self.alive
        return int((a & (self.team == 0)).sum()), int((a & (self.team == 1)).sum())

    # ------------------------------------------------------------------ simulation
    def step(self, dt: float) -> None:
        t0 = time.perf_counter()
        self.tick += 1
        if self.phase == PHASE_LOBBY:        # salon : rien ne bouge, on attend qu'un joueur lance la partie
            return
        if self.s.lobby:                     # plus aucun joueur assis : la partie est abandonnée (retour au salon)
            self.empty_t = 0.0 if self.humans else self.empty_t + dt
            if self.empty_t >= EMPTY_RESET:
                self.restart()
                return
        self.ramparts.refresh()
        self._update_spells(dt)
        self._update_abilities(dt)
        self._update_regen(dt)
        self._update_factions(dt)
        self._update_status(dt)
        self.liches.step(dt)                              # (son bouclier vaut pour les dégâts de ce pas)
        self.dragons.step(dt)
        self.worms.step(dt)                               # avant le choix des cibles : sous terre, il n'en est plus une
        a = self.alive
        sold = np.flatnonzero(a & (self.team == 0))
        mons = np.flatnonzero(a & (self.team == 1))
        x, y = self.x, self.y
        kind = self.kind

        work = np.flatnonzero(a & (self.team == 2))       # ouvriers : des proies, mais ni régiment ni moral
        self.mobs.step(dt, sold)
        self.raiders.step(dt, sold)
        self.dark.step()

        mons0 = mons
        # --- 1. Qui attaque qui (voisinage par grille, 9 cases autour)
        vamp = self._live_vampires(dt)
        prey = np.r_[sold[~self.u_air[sold]], work, vamp]  # un héros en plein vol est hors d'atteinte
        m_reach = self.ks[kind[mons], REACH]
        m_target = _nearest_in_reach(x, y, mons, m_reach, prey, CELL, self.w, self.h)
        far = np.flatnonzero(m_reach >= 60)               # cracheurs : leur portée dépasse les cases voisines de CELL
        if len(far):
            m_target[far] = _nearest_in_reach(x, y, mons[far], m_reach[far], prey, 128, self.w, self.h,
                                              math.ceil(float(m_reach[far].max()) / 128.0))
        bodies = mons[HAS_BODY[kind[mons]]]               # boss à face et dos (au plus quelques-uns)
        self._boss_front(bodies, mons, m_target, prey if not self.ramparts.any else prey[~self.on_wall(prey)])
        frozen = (self.ice_t[mons] > 0) | CAMPS[kind[mons]]   # immobilisé : il ne frappe plus rien ni personne
        if self.boss_hold:
            frozen |= np.isin(mons, list(self.boss_hold))
        frozen |= self.mobs.busy(mons) | self.raiders.idle_hands(mons)
        m_target[frozen] = -1
        for rule in self.rules.values():                  # (appât des steppes…)
            rule.aim_monsters(mons, m_target)
        self._taunted(mons, m_target)
        if self.ramparts.any:
            self._wall_shelter(mons, m_target, prey)
        low = mons[~self.u_air[mons]] if self.dragons.list else mons     # à portée de la mêlée (pas un dragon en vol)
        melee = sold[self.ks[kind[sold], REACH] < 60]
        ranged = sold[self.ks[kind[sold], REACH] >= 60]
        s_target = np.full(CAP, -1, dtype=np.int64)
        # La mêlée frappe tout monstre à sa portée, y compris un volant descendu mordre (sinon il serait intouchable)
        s_target[melee] = _nearest_in_reach(x, y, melee, self.ks[kind[melee], REACH], low, CELL, self.w, self.h)
        self.nests.reach(melee, s_target)
        for b in bodies[~self.u_air[bodies]].tolist():    # un géant se frappe depuis son bord
            idle = melee[s_target[melee] < 0]
            near = np.hypot(x[idle] - x[b], y[idle] - y[b])
            s_target[idle[near <= self.ks[kind[idle], REACH] + BOSS_BODIES[int(kind[b])].size]] = b
        far = melee[self.u_reach[melee] > 0]              # héros à longue allonge (Drake)
        if len(far):
            s_target[far] = _nearest_in_reach(x, y, far, self.u_reach[far], low, 128, self.w, self.h)
            self.nests.reach(far, s_target)
        rr = self.ks[kind[ranged], REACH]
        if self.ramparts.any:                             # du haut d'un mur, la mêlée n'atteint pas le dehors
            k = melee[s_target[melee] >= 0]
            k = k[(self.ks[kind[s_target[k]], FLY] <= 0) & ~self.u_fly[k] & self.ramparts.sheltered(s_target[k], k)]
            s_target[k] = -1
        hi = self._on_high(x, y) if self._tall() else None   # par unité : sur un plateau ?
        if hi is not None:
            rr = np.where(hi[ranged], rr * HIGH_REACH, rr)
        if self._f_on:                                    # facteurs de faction : portée, puis dégâts donnés et reçus
            rr = rr * self.f_reach[self.reg[ranged]]
        least = MIN_REACH[kind[ranged]]
        need = np.ceil(rr / 128.0).astype(np.int64).clip(1, 6)      # portée > 128 px : plus de cases voisines lues
        for rule in self.rules.values():                  # cibles prioritaires d'une faction (monstres marqués)
            rule.aim(melee, ranged, rr, least, s_target)
        free = (s_target[ranged] < 0) & ~OWN_AIM[kind[ranged]]    # (cible choisie par leur faction)
        for rings in np.unique(need[free]):
            sel = free & (need == rings)
            s_target[ranged[sel]] = _nearest_in_reach(x, y, ranged[sel], rr[sel], mons, 128, self.w, self.h,
                                                      int(rings), least[sel])
        for rule in self.rules.values():
            rule.aim_burst(s_target, mons, hi)
        if len(low) < len(mons):                          # (une règle de faction a pu désigner le dragon à sa mêlée)
            s_target[melee[(s_target[melee] >= 0) & self.u_air[s_target[melee]]]] = -1
        routing = np.zeros(CAP, dtype=bool)
        routing[sold] = self.reg_state[self.reg[sold]] == REG_ROUT
        s_target[routing | self.u_mute] = -1              # une troupe en déroute ne se bat plus
        s_target[sold[ROOT_MIN[kind[sold]] > self.reg_cran[self.reg[sold]]]] = -1     # canons pas encore en batterie
        fire = self._fire_factor(ranged)                  # tir en marche, munitions
        if fire is not None:
            s_target[ranged[fire[ranged] <= 0]] = -1
        if self.paths_mode or hi is not None:             # tirs reçus : les monstres visés poursuivent leurs tireurs
            sh = ranged[s_target[ranged] >= 0]
            if not self.paths_mode:                       # sans chemins, la carte de flux vise déjà les soldats : seuls
                sh = sh[hi[sh]]                           # les tirs venus d'un plateau changent leur route
            if hi is not None:                            # nouvelle colère : contre qui ? un tir d'en haut l'emporte
                self._anger(s_target[sh], hi[sh])
            else:
                self._anger(s_target[sh], np.zeros(len(sh), dtype=bool))
        melee_hit = melee[s_target[melee] >= 0]
        self._contact = np.bincount(self.reg[melee_hit], minlength=len(self.reg_state)) > 0
        # Les monstres qui n'ont personne à leur portée attaquent un bâtiment (C1)
        m_bld = self._building_targets(mons, (m_target < 0) & ~frozen & ~self.dark.through(mons))
        v_target = self._vampire_targets(vamp, low)
        cast = self.spell_by.copy()                       # sorts seuls, sans les tours (_hero_kills)
        big = np.flatnonzero(cast >= 0)
        if len(big):
            self.spell_dmg[big] *= self.aug.giants(cast[big], kind[big]) * self.relics.blade(cast[big], big)
        for b in bodies[(self.spell_src[bodies] >= 0) & (self.spell_src[bodies] % sc.N_SRC == HERO)].tolist():
            if (u := self.hero_unit(int(self.spell_by[b]))) >= 0:      # sort d'un héros : il vient d'où est le héros
                self.spell_dmg[b] *= self._boss_side(b, x[[u]], y[[u]])[0]
        self._tower_hits = None
        self._update_towers(mons, dt)                     # tirs des tours (étape C2) : dégâts comptés comme un sort
        for rule in self.rules.values():                  # coups retardés, munitions
            rule.fire_step(s_target, fire, dt)

        # --- 2. Dégâts (continus : dps x dt)
        dmg = np.zeros(CAP)
        hit = mons[m_target >= 0]
        m_dmg = self.ks[kind[hit], DPS] * self.u_atk[hit] * self.slow[hit] * dt      # u_atk : champions
        if len(hit) and (self.reg_form == TESTUDO).any():
            m_dmg = m_dmg * self._guard_mult(hit, m_target[m_target >= 0])
        if hi is not None:                                # cracheurs tirant d'en bas sur un plateau
            up = (self.ks[kind[hit], REACH] >= 60) & hi[m_target[m_target >= 0]] & ~hi[hit]
            m_dmg = np.where(up, m_dmg * HIGH_COVER, m_dmg)
        np.add.at(dmg, m_target[m_target >= 0], m_dmg)
        for owner, h in enumerate(self.heroes):           # coups de mêlée renvoyés (Représailles du Paladin)
            if h.mechanic is not None and h.mechanic.thorns and (u := self.hero_unit(owner)) >= 0:
                k = (m_target[m_target >= 0] == u) & (self.ks[kind[hit], REACH] < 60)
                self.hit_units(owner, hit[k], m_dmg[k] * h.mechanic.thorns, HERO)
        self._monster_specials(hit, m_target[m_target >= 0], dmg, dt)
        bitten = self._vampire_blows(vamp, v_target, mons, dmg, dt)
        if self.tick % HEAL_EVERY == 0:
            self._shaman_heal(mons, dt * HEAL_EVERY)
        atk = sold[s_target[sold] >= 0]
        for rule in self.rules.values():
            rule.fight(atk, m_target[m_target >= 0])
        a_form = self.reg_form[self.reg[atk]]                 # formation : charge et frappe (content/formations.py)
        boost = np.where(self.reg_charge[self.reg[atk]] > 0, 1.0 + (KIND_CHARGE[kind[atk]] - 1.0) * FORM_CHARGE[a_form],
                         1.0)
        boost *= BONUS[kind[atk], kind[s_target[atk]]] * self.u_atk[atk] * FORM_ATTACK[a_form]   # u_atk : héros
        if self._res_atk_on:                                 # recherches de l'atelier (étape C4)
            boost *= self.res_atk[self.reg_owner[self.reg[atk]], kind[atk]]
        if self.forge.any:
            boost *= self.forge.atk[self.reg_owner[self.reg[atk]]]
        if self._f_on:
            boost *= self.f_atk[self.reg[atk]]
        if fire is not None:
            boost *= fire[atk]
        if hi is not None:                                   # tirs du bas vers le haut d'un plateau
            boost[(self.ks[kind[atk], REACH] >= 60) & hi[s_target[atk]] & ~hi[atk]] *= HIGH_COVER
        for rule in self.rules.values():                     # bonus et effets de faction contre la cible (flancs…)
            rule.strike(atk, s_target[atk], boost)
        big = np.flatnonzero(kind[atk] == HERO)
        if len(big):
            who, prey = self.reg_owner[self.reg[atk[big]]], s_target[atk[big]]
            boost[big] *= self.aug.giants(who, kind[prey]) * self.relics.blade(who, prey)
        blow = self.ks[kind[atk], DPS] * boost * dt
        one = np.flatnonzero(BURST[kind[atk]])               # tireurs par coups : tout ou rien
        if len(one):
            blow[one] = self._burst_blows(atk[one], s_target, boost[one], dt, fire)
        if self.champions.any or len(self.mobs.pavises):     # champion cuirassé, pavois : tirs directs seulement
            far = np.flatnonzero((self.ks[kind[atk], REACH] >= 60) & ~ZONE[kind[atk]])
            aimed = s_target[atk[far]]
            blow[far] *= self.champions.armor(aimed) * self.mobs.cover(aimed, x[atk[far]], y[atk[far]])
        if self.dark.any:
            blow *= self.dark.cover(dk.DULL[kind[atk]], s_target[atk], x[atk], y[atk])
        for b in bodies.tolist():
            on = np.flatnonzero(s_target[atk] == b)
            blow[on] *= self._boss_side(b, x[atk[on]], y[atk[on]])
        np.add.at(dmg, s_target[atk], blow)
        parts = [(s_target[atk], self.reg_owner[self.reg[atk]], kind[atk], blow)]      # pour le tableau des scores
        for i in np.flatnonzero(self.u_leech[atk] > 0):      # vol de vie (héros seulement : 4 au plus)
            u = int(atk[i])
            v = int(s_target[u])
            drunk = min(blow[i] * self.u_taken[v], self.hp[v])
            self.heal_hero(int(self.reg_owner[self.reg[u]]), self.u_leech[u] * drunk)
        self._reload(ranged, s_target, dt)
        self._visible_shots(atk, s_target, dt if fire is None else dt * fire)
        mag = atk[ZONE[kind[atk]] & ~BURST[kind[atk]]]
        if len(mag) and len(mons):
            # Dégâts de zone : chaque sort touche aussi tous les monstres de la case de sa cible
            rows = self.h // SPLASH_CELL + 1                   # index de case = colonne * nb de lignes + ligne
            t = s_target[mag]
            cell = (x[t] // SPLASH_CELL).astype(np.int64) * rows + (y[t] // SPLASH_CELL).astype(np.int64)
            zw = self.ks[kind[mag], DPS] * (SPLASH * dt)
            if self._res_atk_on:
                zw = zw * self.res_atk[self.reg_owner[self.reg[mag]], kind[mag]]
            if self.forge.any:
                zw = zw * self.forge.atk[self.reg_owner[self.reg[mag]]]
            if self._f_on:
                zw = zw * self.f_atk[self.reg[mag]]
            if fire is not None:
                zw = zw * fire[mag]
            zone = np.bincount(cell, weights=zw,
                               minlength=(self.w // SPLASH_CELL + 1) * rows)
            mc = (x[mons] // SPLASH_CELL).astype(np.int64) * rows + (y[mons] // SPLASH_CELL).astype(np.int64)
            dmg[mons] += zone[mc]
            by_zone = self._zone_parts(mag, cell, zw, mons, mc, len(zone))
            for b in bodies.tolist():                     # zone : armure moyenne selon la place des tireurs
                c = mc[mons == b][0]
                on = cell == c
                if on.any():
                    side = np.average(self._boss_side(b, x[mag[on]], y[mag[on]]), weights=zw[on] + 1e-12)
                    dmg[b] += zone[c] * (side - 1.0)
                    for hurt, _, _, raw in by_zone:
                        raw[hurt == b] *= side
            parts += by_zone
            for rule in self.rules.values():
                parts += rule.zone(dmg, mag, cell, zw, mons, mc, rows) or []
        self._flank_pressure(mons, m_target, dt)
        self._update_bosses(dt)                           # attaques de zone des boss (annonce, puis chute)
        if self.aoe_hit:
            dmg += np.where(self.u_air, 0.0, self.aoe_dmg)     # un héros en l'air ou en brume est hors d'atteinte
            self.aoe_dmg[:] = 0.0
            self.aoe_hit = False
        spelled = np.flatnonzero(self.spell_by >= 0)       # dégâts des sorts (étape H4), lancés depuis le pas dernier
        if len(spelled):
            dmg += self.spell_dmg
        taken = self.u_taken                              # u_taken : armure d'un héros (1 pour les autres)
        if self.s.ai_hp != 1.0:                           # bonus de PV des commandants IA (soldats seulement)
            fac = np.array([1.0 if o in self.humans else 1.0 / self.s.ai_hp for o in range(OWNERS)])
            taken = taken * np.where(self.team == 0, fac[self.reg_owner[self.reg]], 1.0)
        if self._res_taken_on:                            # armures de l'atelier (étape C4 ; pas pour un révolté)
            taken = taken * np.where(self.team == 0, self.res_taken[self.reg_owner[self.reg], self.kind], 1.0)
        if self.forge.any:                                # armures de la forge : troupes et héros
            taken = taken * np.where(self.team == 0, self.forge.taken[self.reg_owner[self.reg]], 1.0)
        if self._f_on:
            taken = taken * np.where(self.team == 0, self.f_taken[self.reg], 1.0)
        loss = np.where(self.u_safe, 0.0, dmg * taken)
        for rule in self.rules.values():
            rule.hurt(loss)
        for owner, h in enumerate(self.heroes):           # dégâts pris à la place d'un allié (Paladin)
            if h.mechanic is not None and h.mechanic.guards and (u := self.hero_unit(owner)) >= 0:
                h.mechanic.on_loss(self, owner, u, loss)
        self.hp -= loss
        self.mobs.hurt(loss)
        if self.phase in (PHASE_PAUSE, PHASE_WAVE):
            self.scores.time += dt
            self.scores.hits(parts + self._other_parts(spelled), loss, self.hp)
            self.scores.suffered(sold, loss, self.hp)
        if (m_bld >= 0).any():
            self._hit_buildings(m_bld, mons, dt)
        self.aug.last_breath()
        dead = a & (self.hp <= 0)
        self.raiders.fallen(dead, atk, s_target)
        if len(spelled):
            self.spell_dmg[spelled] = 0.0
        if dead.any():
            if self.loot_zones or self.night:
                self._mark_loot(np.flatnonzero(dead & (self.team == 1)))
            self._share_gold(atk, s_target, dead)
            for rule in self.rules.values():
                rule.kills(atk, s_target, dead)
            if len(spelled):
                self._spell_kills(spelled, atk, s_target, dead)
            self._vampire_kills(bitten, atk, s_target, dead)
            self._hero_kills(cast, s_target, dead)
            if self.loot_zones or self.night:
                self.loot[:] = 1.0
            dead_s = np.flatnonzero(dead & (self.team == 0))
            if len(dead_s):
                if self.phase in (PHASE_PAUSE, PHASE_WAVE):
                    self.scores.fallen(dead_s)
                losses = np.bincount(self.reg[dead_s], minlength=len(self.reg_state))
                lost = (losses * MORALE_PER_DEATH * MORALE_TAKEN[self.reg_kind]
                        * (REG_SIZE / self.reg_cap)         # un mort pèse la même part du régiment
                        * self._morale_factor())            # règles de faction
                self.reg_morale -= lost
                self.reg_loss[:, 0] += lost
            if self.phase in (PHASE_PAUSE, PHASE_WAVE):       # (le bilan ne bouge plus une fois la partie finie)
                self.kills += int((dead & (self.team == 1)).sum())
            fallen = np.flatnonzero(dead & (self.team == 1) & IS_BOSS[kind])
            self.aug.bosses_down(len(fallen))
            if self.endless:                               # un répit pour le château
                n_boss = int(np.isin(kind[fallen], el.BOSSES).sum())
                self.base_hp = min(self.base_hp_max, self.base_hp + el.BOSS_HQ * n_boss)
            self.relics.boss_down(fallen)
            if self.champions.any:
                self.champions.fallen(dead)
            self.alive[dead] = False
            self._split_dead(np.flatnonzero(dead & (self.team == 1) & (SPLIT_COUNT[kind] > 0)))
            for u in work[dead[work]]:
                self._worker_lost(int(u))
            work = work[~dead[work]]
            sold = sold[~dead[sold]]
            mons = mons[~dead[mons]]
            v_target = v_target[~dead[vamp]]
            vamp = vamp[~dead[vamp]]
        self.nests.step(dt)                               # nids rasés, couvées lâchées
        self.relics.step(dt)                              # reliques ramassées, leurs auras

        if len(spelled):
            self.spell_by[spelled] = -1
            self.spell_src[spelled] = -1
        self.raiders.burst()                              # barils des sapeurs morts à ce pas
        # --- 3. Mouvement des monstres : carte de flux (au sol) ou ligne droite (volants)
        if self.tick % FLOW_EVERY == 1 and not self.paths_mode:
            self._update_flow(self._lure(sold), work)
        mx, my = x[mons], y[mons]
        fly = self.ks[kind[mons], FLY] > 0
        fx, fy = _sample(self.fdx, self.fdy, mx, my)
        if self.paths_mode:
            fx, fy = self._path_steer(mons, mx, my, fx, fy, fly, self._lure(sold), np.r_[work, vamp])
        elif self._tall():
            fx, fy = self._chase_steer(mons, mx, my, fx, fy, ~fly & (self.m_angry[mons] > self.tick)
                                       & ~self.raiders.deaf(mons), self._lure(sold))
        # Chacun oscille lentement autour du flux (phase propre) : la horde s'étale en nappe
        sway = SWAY * self.wobble[mons] * np.sin(self.tick * 0.05 + mons * 1.7)
        cs, sn = np.cos(sway), np.sin(sway)
        fx, fy = fx * cs - fy * sn, fx * sn + fy * cs
        gx_, gy_ = np.full(len(mons), self.bx), np.full(len(mons), self.by)
        if fly.any():                                      # volants : droit sur les tireurs de l'arrière (harcèlement)
            gx_[fly], gy_[fly] = self._flier_goals(mx[fly], my[fly])
        dx = np.where(fly, gx_ - mx, fx)
        dy = np.where(fly, gy_ - my, fy)
        self.raiders.steer(mons, dx, dy)
        aim = np.full(CAP, -1, dtype=np.int64)            # cible de chacun (calculée avant les morts de ce pas)
        aim[mons0] = m_target
        self.dark.steer(mons, dx, dy, aim[mons], dt)
        self.nests.steer(mons, dx, dy, sold)              # les gardes d'un nid ne suivent pas la horde
        for rule in self.rules.values():
            rule.steer_monsters(mons, dx, dy)
        self._taunt_steer(mons, dx, dy)
        norm = np.hypot(dx, dy) + 1e-9
        spd = self.ks[kind[mons], SPEED] * self.slow[mons] * self.aug.monster_speed() * self.nests.pace(mx, my, fly)
        spd = self.dark.pace(mons, self.mobs.pace(mons, spd * self.champions.pace(mons)))
        if self.night:
            spd = spd * NIGHT_SPEED
        # (m_target a été calculé avant les morts : on le réaligne sur les monstres encore vivants)
        mt_full = np.full(CAP, -1, dtype=np.int64)
        mt_full[mons0] = m_target
        tgt_alive = mt_full[mons]
        fighting = (tgt_alive >= 0) & self.alive[np.maximum(tgt_alive, 0)]
        mb_full = np.full(CAP, -1, dtype=np.int64)
        mb_full[mons0] = m_bld
        at_bld = mb_full[mons]
        at_bld = np.where(self.b_type[np.maximum(at_bld, 0)] >= 0, at_bld, -1)          # bâtiment encore debout
        fighting |= at_bld >= 0
        striking = fighting
        fighting = fighting & ~self.dark.through(mons)    # un spectre frappe sans s'arrêter
        bodies = bodies[self.alive[bodies]]
        turned = self.face[bodies].copy()
        self.vx[mons] = np.where(fighting, 0.0, dx / norm * spd)
        self.vy[mons] = np.where(fighting, 0.0, dy / norm * spd)
        self.anim[mons] = np.where(striking, ANIM_ATTACK, np.where(self.ice_t[mons] > 0, ANIM_IDLE, ANIM_WALK))
        tx = np.where(at_bld >= 0, self.b_x[np.maximum(at_bld, 0)],
                      np.where(fighting, x[np.maximum(tgt_alive, 0)], mx + dx))
        ty = np.where(at_bld >= 0, self.b_y[np.maximum(at_bld, 0)],
                      np.where(fighting, y[np.maximum(tgt_alive, 0)], my + dy))
        self.face[mons] = np.arctan2(ty - my, tx - mx)
        k = mons[self.mobs.busy(mons)]                    # sanglier lancé (ou qui va l'être) : droit devant
        self.face[k] = np.arctan2(self.mobs.uy[k], self.mobs.ux[k])
        self.anim[k] = np.where(self.mobs.rushing(k), ANIM_ATTACK, ANIM_IDLE)
        self.raiders.pose(mons, ANIM_IDLE, ANIM_ATTACK)
        self._boss_turn(bodies, turned, sold, dt)
        self._move_vampires(vamp, v_target, mons)

        # --- 4. Mouvement des soldats : rejoindre son slot, ou fuir vers le QG en déroute
        if self.s.ai_help and self.tick % aih.EVERY == 0 and self.phase in (PHASE_PAUSE, PHASE_WAVE):
            self.support.update(aih.EVERY * dt)
        if self.tick % AI_EVERY == 0:
            self._update_ai()
        self._update_regiments(dt, sold)
        self._update_heroes(dt)
        sold = np.flatnonzero(self.alive & (self.team == 0))
        if len(sold):
            r = self.reg[sold]
            rout = self.reg_state[r] == REG_ROUT
            f = self.reg_face[r]
            lx, ly = slot_offsets(self.reg_form[r], self.reg_files[r], self.reg_alive[r], self.slot[sold], 1.0)
            lx, ly = lx * self.reg_gap[r], ly * self.reg_gap[r]
            gx =self.reg_cx[r] + lx * np.cos(f) - ly * np.sin(f)
            gy = self.reg_cy[r] + lx * np.sin(f) + ly * np.cos(f)
            sx, sy = x[sold], y[sold]
            guide = None
            if self._tall():                               # falaises, murailles : place rabattue, traînards guidés
                gx, gy, guide = self._around_cliffs(sold, r, rout, sx, sy, gx, gy)
            ddx, ddy = gx - sx, gy - sy
            d = np.hypot(ddx, ddy) + 1e-9
            spd = self.ks[kind[sold], SPEED] * self.u_speed[sold] * self.f_speed[r]     # u_speed : vitesse d'un héros
            v = np.minimum(spd, d * 3.0)                   # ralentit en arrivant (pas de tremblement)
            vx, vy = ddx / d * v, ddy / d * v
            if guide is not None:
                vx = np.where(guide[0], guide[1] * spd, vx)
                vy = np.where(guide[0], guide[2] * spd, vy)
            # Déroute : descente de la carte de flux vers le QG, avec un écart propre à chacun (désordre)
            bx, by = _sample(self.bdx, self.bdy, sx, sy)
            ang = np.arctan2(by, bx) + self.wobble[sold] * 0.7
            rv = spd * 1.25
            vx = np.where(rout, np.cos(ang) * rv, vx)
            vy = np.where(rout, np.sin(ang) * rv, vy)
            st = s_target[sold]
            st_ok = (st >= 0) & self.alive[np.maximum(st, 0)]
            melee_fight = st_ok & (self.ks[kind[sold], REACH] < 60)
            # Au corps à corps on tient sa place : on ne poursuit pas, mais on y revient doucement si la pression de
            # la foule nous en a écarté (sinon la ligne se distend et s'ouvre)
            # (sauf un héros qui a un ordre de marche : il peut se dégager, comme dans un MOBA)
            hold = melee_fight & ~(self.reg_hero[r] & self.reg_moving[r]) & ~self.reg_pass[r]   # (charge fantôme)
            slow = np.minimum(1.0, HOLD_SPEED / (np.hypot(vx, vy) + 1e-9))
            vx = np.where(hold, vx * slow, vx)
            vy = np.where(hold, vy * slow, vy)
            # Les soldats de régiments différents ne se superposent pas (ceux d'un même régiment tiennent leur place)
            solid = ~self.u_fly[sold]                      # un héros volant passe au-dessus : ni poussé, ni pousseur
            spx, spy = np.zeros(len(sold)), np.zeros(len(sold))
            spx[solid], spy[solid] = _apart(x, y, self.reg, sold[solid], SEP_R, CELL // 2, self.w, self.h)
            if not solid.all():
                rx, ry = self._ruffle(sold, d)             # … mais il bouscule les rangs qu'il survole
                spx += rx / SEP_PUSH
                spy += ry / SEP_PUSH
            vx = np.where(rout, vx, vx + spx * SEP_PUSH)
            vy = np.where(rout, vy, vy + spy * SEP_PUSH)
            self.vx[sold], self.vy[sold] = vx, vy
            moving = np.hypot(vx, vy) > 8
            self.anim[sold] = np.where(rout, ANIM_ROUT, np.where(st_ok, ANIM_ATTACK,
                                                                 np.where(moving, ANIM_WALK, ANIM_IDLE)))
            face = np.where(moving, np.arctan2(vy, vx), f)
            face = np.where(st_ok, np.arctan2(y[np.maximum(st, 0)] - sy, x[np.maximum(st, 0)] - sx), face)
            self.face[sold] = face

        # --- 5. Écartement de la foule : on pousse chacun vers les cases moins denses (effet « fluide »)
        # (les ouvriers se faufilent : voir _update_workers ; un ver sous terre ne touche personne)
        act = np.flatnonzero(self.alive & (self.team != 2) & (self.team != UNDER))
        dcols, drows = self.dcols, self.drows
        dcx = np.clip((x[act] // DCELL).astype(np.int64), 0, dcols - 1)
        dcy = np.clip((y[act] // DCELL).astype(np.int64), 0, drows - 1)
        # Densité (unités par case) puis sa pente, lue SEULEMENT aux cases occupées : mêmes valeurs que np.gradient
        # sur toute la grille (différences centrées, d'un seul côté au bord), mais le coût ne dépend plus de la
        # taille de la carte (grille gardée d'un pas à l'autre et remise à zéro case par case)
        rows = drows + 2
        flat = (dcx + 1) * rows + dcy + 1

        def slope(dens, f, cx, cy):
            np.add.at(dens, f, 1.0)
            gx = np.where(cx == 0, dens[f + rows] - dens[f],
                          np.where(cx == dcols - 1, dens[f] - dens[f - rows], (dens[f + rows] - dens[f - rows]) / 2))
            gy = np.where(cy == 0, dens[f + 1] - dens[f],
                          np.where(cy == drows - 1, dens[f] - dens[f - 1], (dens[f + 1] - dens[f - 1]) / 2))
            dens[f] = 0.0
            return gx, gy

        gx, gy = slope(self._dens, flat, dcx, dcy)
        coef = np.where(self.team[act] == 1, CROWD_PUSH_MONSTER, CROWD_PUSH)
        push_x = -gx * coef
        push_y = -gy * coef
        # Poussée plafonnée : sinon, dans une mêlée tassée, elle fait sauter les monstres par-dessus la ligne
        pn = np.hypot(push_x, push_y)
        cap = np.minimum(1.0, CROWD_PUSH_MAX / (pn + 1e-9))
        push_x *= cap
        push_y *= cap
        # Monstres : la part de la poussée due aux SOLDATS est plafonnée sous leur vitesse de marche (x SOLDIER_REPEL),
        # celle due aux autres monstres reste entière (la nappe). Sinon un monstre isolé devant un régiment dense était
        # repoussé plus vite qu'il ne marche et restait coincé hors de portée (une vague attendait WAVE_TIMEOUT).
        mon = np.flatnonzero(self.team[act] == 1)
        if len(mon):
            mgx, mgy = slope(self._dens_m, flat[mon], dcx[mon], dcy[mon])      # pente de la densité des monstres
            px, py = -mgx * CROWD_PUSH_MONSTER, -mgy * CROWD_PUSH_MONSTER
            k = np.minimum(1.0, CROWD_PUSH_MAX / (np.hypot(px, py) + 1e-9))
            sx, sy = -(gx[mon] - mgx) * CROWD_PUSH_MONSTER, -(gy[mon] - mgy) * CROWD_PUSH_MONSTER   # part des soldats
            ks = np.minimum(1.0, SOLDIER_REPEL * self.ks[kind[act[mon]], SPEED] * self.slow[act[mon]]
                            / (np.hypot(sx, sy) + 1e-9))
            push_x[mon] = px * k + sx * ks
            push_y[mon] = py * k + sy * ks
        in_line = (self.team[act] == 0) & (self.reg_state[np.maximum(self.reg[act], 0)] != REG_ROUT)
        push_x[in_line] *= 0.15                            # les rangs tiennent ; les monstres s'écartent
        push_y[in_line] *= 0.15
        among = self.team[act] == VAMPIRE                  # un vampire naît dans la horde : elle ne l'en chasse pas
        push_x[among] *= 0.15
        push_y[among] *= 0.15
        fly_act = (self.ks[kind[act], FLY] > 0) | self.u_fly[act]  # les volants survolent la foule (sinon une
        push_x[fly_act] = 0.0                              # chauve-souris reste en vol stationnaire devant la ligne,
        push_y[fly_act] = 0.0                              # hors de portée de tous : la vague ne finit jamais)

        if self.dark.heading:                              # un bloc serré ne se laisse pas disperser
            ranks = self.dark.block[act] >= 0
            push_x[ranks] *= dk.STEADY
            push_y[ranks] *= dk.STEADY
        ghost = (self.kind[act] == dk.SPECTRE) & (self.team[act] == 1) if self.dark.ghosts else None
        if ghost is not None:                              # la foule ne pousse pas un spectre
            push_x[ghost] = push_y[ghost] = 0.0

        vx = self.vx[act] + push_x
        vy = self.vy[act] + push_y
        # Gelé (ou nid) : la foule ne le déplace pas (une projection, si)
        iced = (self.ice_t[act] > 0) | ROOTED[kind[act]]
        if self.boss_hold:
            iced |= np.isin(act, list(self.boss_hold))
        iced |= self.mobs.held(act) | self.raiders.held(act)
        vx[iced] = vy[iced] = 0.0
        thrown = self.kb_t[act] > 0                        # projeté (atterrissage du Drake) : il glisse malgré lui
        if thrown.any():
            vx[thrown], vy[thrown] = self.kb_vx[act[thrown]], self.kb_vy[act[thrown]]
            self.kb_t[act[thrown]] -= dt
        # Vitesse totale plafonnée : un snapshot (0,1 s) transmet au plus ±15,9 px par unité (127 / 8 px)
        vn = np.hypot(vx, vy)
        lim = np.minimum(1.0, MAX_UNIT_SPEED / (vn + 1e-9))
        nx = x[act] + vx * lim * dt
        ny = y[act] + vy * lim * dt
        nx = np.clip(nx, 2, self.w - 2)
        ny = np.clip(ny, 2, self.h - 2)
        flying = fly_act
        # Les soldats qui tiennent la ligne forment un MUR pour les monstres au sol (grille d'occupation)
        self._update_walls()
        occ = self._occupancy() | self.wall_occ             # palissades terminées (étape C3) : même mur
        if self.light_walls:
            self._light_occ(occ)
        self._occ = occ
        # (un sanglier lancé et un rôdeur en plein bond passent les rangs ; retombé parmi eux, il s'y faufile)
        amid = self.raiders.inside[act]
        if amid.any():
            amid &= self._occ[_occ_index(np.clip(x[act], 2, self.w - 2), np.clip(y[act], 2, self.h - 2), self.orows)]
            self.raiders.inside[act] = amid
        ground_mon = ((self.team[act] == 1) & ~flying & ~self.mobs.rushing(act) & ~self.raiders.airborne(act)
                      & ~amid)
        if ghost is not None:                              # murailles et murs de lumière seulement
            ground_mon &= ~ghost
            solid = self.ramparts.grid == rmp.FACE if self.ramparts.any else np.zeros_like(self.wall_occ)
            if self.light_walls:
                self._light_occ(solid)
            ghost &= ~solid[_occ_index(np.clip(x[act], 2, self.w - 2), np.clip(y[act], 2, self.h - 2), self.orows)]
        ox0 = np.clip(x[act], 2, self.w - 2)               # (une place de départ peut tomber hors du terrain)
        oy0 = np.clip(y[act], 2, self.h - 2)

        ramp = self.ramparts                               # face d'une muraille : infranchissable pour un soldat à pied
        walker = None
        if ramp.any:
            r = np.maximum(self.reg[act], 0)
            walker = ((self.team[act] == 0) & ~flying & (self.reg_state[r] != REG_ROUT) & ~self.reg_climb[r]
                      & ~ramp.climb[act] & (ramp.at(ox0, oy0) != rmp.FACE))

        def blocked_at(px, py):
            wall = self.blocked[(px // CELL).astype(np.int64), (py // CELL).astype(np.int64)]
            k = _occ_index(px, py, self.orows)
            line = occ[k] & ground_mon
            if amid.any():
                line = line | (self.wall_occ[k] & amid)
            if ghost is not None:
                line = line | (solid[k] & ghost)
            if walker is not None:
                line = line | (walker & (ramp.at(px, py) == rmp.FACE))
            return (wall | line) & ~flying

        # Qui est déjà « dans le mur » (un soldat a bougé sur lui) en est éjecté à reculons, à l'opposé du flux qui
        # le mène aux soldats : il ressort du côté d'où il vient, jamais de l'autre côté de la ligne.
        inside = occ[_occ_index(ox0, oy0, self.orows)] & ground_mon & ~iced   # (gelé : il reste)
        if inside.any():
            fx, fy = _sample(self.fdx, self.fdy, ox0[inside], oy0[inside])
            nx[inside] = np.clip(ox0[inside] - fx * EJECT_SPEED * dt, 2, self.w - 2)
            ny[inside] = np.clip(oy0[inside] - fy * EJECT_SPEED * dt, 2, self.h - 2)
            for w, band in self._light_bands(ox0, oy0) if self.light_walls else ():
                band &= inside                             # pris dans un mur de lumière : dehors, côté ennemi
                nx[band] = np.clip(ox0[band] + w["nx"] * EJECT_SPEED * dt, 2, self.w - 2)
                ny[band] = np.clip(oy0[band] + w["ny"] * EJECT_SPEED * dt, 2, self.h - 2)
        stop = blocked_at(nx, ny) & ~inside
        wall_in = inside & self.blocked[(nx // CELL).astype(np.int64), (ny // CELL).astype(np.int64)]
        nx = np.where(wall_in, ox0, nx)
        ny = np.where(wall_in, oy0, ny)
        if stop.any():
            # Glissement : on garde le déplacement en x seul, sinon en y seul, sinon on reste sur place
            only_x = stop & ~blocked_at(nx, oy0)
            only_y = stop & ~only_x & ~blocked_at(ox0, ny)
            nx = np.where(stop & ~only_x, ox0, nx)
            ny = np.where(stop & ~only_y, oy0, ny)
        x[act], y[act] = nx, ny

        # --- 6. Arrivées au QG : monstres = fuite (on compte), soldats en déroute = retour au dépôt
        d_base = np.hypot(x[act] - self.bx, y[act] - self.by)
        at_base = act[d_base < BASE_R]
        if len(at_base):
            m_in = at_base[(self.team[at_base] == 1) & ~self.u_air[at_base]]
            if self.phase == PHASE_WAVE and 0 < self.s.waves <= self.wave:  # ce boss ne s'enfuit pas : il assiège
                siege = self._final_bosses(m_in)
                m_in = np.setdiff1d(m_in, siege)
                self._besiege(siege, dt)
            self.leaks += len(m_in)
            np.add.at(self.leak_kinds, self.kind[m_in], 1)
            self.base_hp = max(0.0, self.base_hp - float(BASE_DMG[self.kind[m_in]].sum())
                               - self.champions.toll(m_in))
            self.alive[m_in] = False
            s_in = at_base[self.team[at_base] == 0]
            s_in = s_in[self.reg_state[self.reg[s_in]] == REG_ROUT]
            if len(s_in):
                # Les rescapés rejoignent le dépôt de survivants de leur commandant (par type)
                np.add.at(self.depot, (self.reg_owner[self.reg[s_in]], self.kind[s_in]), 1)
                self.alive[s_in] = False

        # --- 7. Économie : revenu de secours, ouvriers (récolte, chantiers), casernes en chantier, recherches
        if BASE_INCOME and self.phase in (PHASE_PAUSE, PHASE_WAVE):
            inc = BASE_INCOME * dt * self._gold_mult()
            self.gold += inc
            self.gold_earned += inc
        self._update_workers(dt)
        self._update_upgrades(dt)                           # casernes qui changent de niveau
        self.ramparts.update(dt)                            # palissade -> muraille -> porte
        self._update_buildings(dt)                          # chantiers : or prélevé au fil de la construction
        self._update_research(dt)                           # recherches de l'atelier (étape C4), idem

        self._birth_vampires()
        # --- 8. La horde : vagues (partie) ou réalimentation continue (horde sans fin)
        n_mons = int(self._horde().sum())
        if self.s.waves:
            self._update_waves(dt, n_mons)
            self._update_day()
        elif n_mons < self.s.monsters and self.tick % 10 == 0:
            self._spawn_monsters(min(self.s.monsters - n_mons, 150))

        ms = (time.perf_counter() - t0) * 1000.0
        self.sim_ms = ms if self.tick == 1 else self.sim_ms * 0.95 + ms * 0.05

    def _flier_goals(self, fx: np.ndarray, fy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """But de chaque volant : le régiment de TIREURS en ligne le plus proche (ils harcèlent l'arrière) ; à défaut le
        régiment en ligne le plus proche ; à défaut le QG. (Au plus 64 régiments : matrice volants x régiments.)"""
        regs = np.flatnonzero((self.reg_state == REG_LINE) & (self.reg_alive > 0) & ~self.reg_hero)
        if not len(regs):
            return np.full(len(fx), self.bx), np.full(len(fx), self.by)
        ranged = regs[self.ks[self.reg_kind[regs], REACH] >= 60]
        pick = ranged if len(ranged) else regs
        d = np.hypot(fx[:, None] - self.reg_cx[pick][None, :], fy[:, None] - self.reg_cy[pick][None, :])
        best = pick[np.argmin(d, axis=1)]
        return self.reg_cx[best], self.reg_cy[best]

    def _monster_specials(self, hit: np.ndarray, target: np.ndarray, dmg: np.ndarray, dt: float) -> None:
        """Particularités des monstres qui frappent un soldat ce pas (`hit` : les monstres, `target` : leurs cibles) :
        coup de ZONE (les soldats proches de la cible encaissent SPLASH_MULT des dégâts), moral perdu par le régiment
        frappé (MORALE_HIT par seconde), tirs VISIBLES des cracheurs. Ne coûte rien sans monstre spécial au contact."""
        if not len(hit):
            return
        k = self.kind[hit]
        wide = np.flatnonzero(SPLASH_R[k] > 0)
        if len(wide):
            sold = np.flatnonzero(self.alive & (self.team == 0) & ~self.u_air)
            sx, sy = self.x[sold], self.y[sold]
            for i in wide:                                    # quelques trolls et boss au plus : boucle acceptable
                t = target[i]
                near = (np.hypot(sx - self.x[t], sy - self.y[t]) < SPLASH_R[k[i]]) & (sold != t)
                if self.ramparts.any and self.ks[k[i], REACH] <= 60 and self.ks[k[i], FLY] <= 0:
                    j = np.flatnonzero(near)                  # (un mur protège aussi du coup de zone)
                    near[j[self.ramparts.sheltered(np.full(len(j), hit[i]), sold[j])]] = False
                dmg[sold[near]] += self.ks[k[i], DPS] * SPLASH_MULT[k[i]] * self.u_atk[hit[i]] * self.slow[hit[i]] * dt
        scary = (MORALE_HIT[k] > 0) & (self.team[target] == 0)   # (un ouvrier n'a pas de moral)
        if scary.any():
            r = self.reg[target[scary]]
            drain = np.bincount(r, weights=MORALE_HIT[k[scary]] * dt, minlength=len(self.reg_state))
            drain *= MORALE_TAKEN[self.reg_kind]
            self.reg_morale -= drain
            self.reg_loss[:, 0] += drain
        if (SHOT_PERIOD[k] > 0).any():
            tgt = np.full(CAP, -1, dtype=np.int64)
            tgt[hit] = target
            self._visible_shots(hit, tgt, dt)

    def _shaman_heal(self, mons: np.ndarray, dt: float) -> None:
        """Chez les monstres : chaque chaman rend HEAL_RATE x PV max par seconde aux monstres à moins de HEAL_R (lui
        compris, jamais un boss). Les soins de plusieurs chamans s'additionnent."""
        shamans = mons[HEAL_RATE[self.kind[mons]] > 0]
        lead = self.champions.with_trait(chp.HEALER)
        if not len(shamans) + len(lead):
            return
        heal = np.zeros(len(mons))
        mx, my = self.x[mons], self.y[mons]
        for sh, rate, r in ([(sh, HEAL_RATE[self.kind[sh]], HEAL_R) for sh in shamans]   # quelques-uns par vague :
                            + [(u, chp.HEAL, chp.HEAL_R) for u in lead]):                 # boucle acceptable
            heal[np.hypot(mx - self.x[sh], my - self.y[sh]) < r] += rate * dt
        top = self.ks[self.kind[mons], HP]
        k = np.flatnonzero((heal > 0) & ~IS_BOSS[self.kind[mons]] & ~CAMPS[self.kind[mons]]
                           & (self.champions.trait[mons] < 0))
        self.hp[mons[k]] = np.minimum(top[k], self.hp[mons[k]] + heal[k] * top[k])

    def _split_dead(self, dead: np.ndarray) -> None:
        """Monstres qui viennent de mourir et se divisent (Mère-Gelée) : leurs petits naissent sur place, sur le même
        chemin que leur parent."""
        for u in dead:
            kind, n = int(SPLIT_KIND[self.kind[u]]), int(SPLIT_COUNT[self.kind[u]])
            # (la place du mort peut être reprise par un petit : on lit tout avant)
            px, py, seg, lane = float(self.x[u]), float(self.y[u]), self.m_seg[u], self.m_lane[u]
            for j in range(n):
                ang = 2 * math.pi * j / n
                i = self._spawn(1, kind, px + 30 * math.cos(ang), py + 30 * math.sin(ang))
                if i >= 0:
                    self.m_seg[i], self.m_lane[i] = seg, lane
                    self.anim[i] = ANIM_WALK

    # ------------------------------------------------------------------ vampires de Dracula (équipe VAMPIRE)
    # Un vampire a le type du monstre qu'il était, en plus fort (les coups des monstres sont réglés contre des
    # soldats) ; il chasse les monstres : personne ne le commande, il traverse les lignes alliées, les monstres se
    # défendent contre lui, il tombe en poussière à la fin. Il ne compte ni dans la vague, ni dans les cibles des
    # soldats, des tours et des sorts. Pas de pouvoir spécial (soin du chaman, attaques annoncées des boss, division
    # des gelées), sauf le coup de zone des gros.
    def raise_vampires(self, owner: int, units: np.ndarray, secs: float, atk: float = 1.0, tough: float = 1.0) -> None:
        """Ces monstres, qui meurent à ce pas, se relèvent au service de `owner` pour `secs` secondes : dégâts x `atk`,
        dégâts reçus / `tough`."""
        self.v_born += [(owner, int(self.kind[u]), float(self.x[u]), float(self.y[u]), secs, atk, tough) for u in units]

    def _birth_vampires(self) -> None:
        """En fin de pas : la place (numéro) d'un mort n'est jamais reprise pendant qu'on lit encore ses attaquants."""
        for owner, kind, x, y, secs, atk, tough in self.v_born:
            if not IS_MONSTER[kind] or CAMPS[kind]:          # un révolté de l'Empire reste mort
                continue
            i = self._spawn(VAMPIRE, kind, x, y)
            if i < 0:
                break
            self.v_owner[i], self.v_t[i] = owner, secs
            self.u_atk[i], self.u_taken[i] = atk, 1.0 / tough
        self.v_born.clear()

    def _live_vampires(self, dt: float) -> np.ndarray:
        """Vampires encore debout à ce pas ; ceux dont le temps est écoulé tombent en poussière."""
        v = np.flatnonzero(self.alive & (self.team == VAMPIRE))
        if len(v):
            self.v_t[v] -= dt
            over = self.v_t[v] <= 1e-9
            self.alive[v[over]] = False
            v = v[~over]
        return v

    def _vampire_targets(self, vamp: np.ndarray, mons: np.ndarray) -> np.ndarray:
        """Monstre frappé par chaque vampire (-1 : aucun à sa portée)."""
        if not len(vamp) or not len(mons):
            return np.full(len(vamp), -1, dtype=np.int64)
        reach = self.ks[self.kind[vamp], REACH]
        out = _nearest_in_reach(self.x, self.y, vamp, reach, mons, CELL, self.w, self.h)
        far = np.flatnonzero(reach >= 60)
        if len(far):
            out[far] = _nearest_in_reach(self.x, self.y, vamp[far], reach[far], mons, 128, self.w, self.h,
                                         math.ceil(float(reach[far].max()) / 128.0))
        return out

    def _vampire_blows(self, vamp: np.ndarray, target: np.ndarray, mons: np.ndarray, dmg: np.ndarray,
                       dt: float) -> tuple[np.ndarray, np.ndarray]:
        """Dégâts des vampires, ajoutés à `dmg` ; renvoie (monstres blessés, commandant du vampire)."""
        on = target >= 0
        v, t = vamp[on], target[on]
        if not len(v):
            self._bites = (t, t, t)
            return t, t
        k = self.kind[v]
        blow = self.ks[k, DPS] * self.u_atk[v] * self.slow[v] * dt * self.forge.force(self.v_owner[v])
        np.add.at(dmg, t, blow)
        hurt, by, raw = [t], [self.v_owner[v]], [blow]
        for i in np.flatnonzero(SPLASH_R[k] > 0):              # gros monstres relevés : une poignée au plus
            near = mons[(np.hypot(self.x[mons] - self.x[t[i]], self.y[mons] - self.y[t[i]]) < SPLASH_R[k[i]])
                        & (mons != t[i])]
            dmg[near] += blow[i] * SPLASH_MULT[k[i]]
            hurt.append(near)
            by.append(np.full(len(near), self.v_owner[v[i]]))
            raw.append(np.full(len(near), blow[i] * SPLASH_MULT[k[i]]))
        full = np.full(CAP, -1, dtype=np.int64)
        full[v] = t
        self._visible_shots(v, full, dt)
        self._bites = (np.concatenate(hurt), np.concatenate(by), np.concatenate(raw))
        return self._bites[:2]

    def _zone_parts(self, mag: np.ndarray, cell: np.ndarray, zw: np.ndarray, mons: np.ndarray, mc: np.ndarray,
                    n_cells: int) -> list[tuple]:
        """Dégâts de zone des tireurs `mag`, répartis par commandant et par type (tableau des scores)."""
        who = self.reg_owner[self.reg[mag]] * sc.N_SRC + self.kind[mag]
        out = []
        for g in np.unique(who):                                 # (une poignée de couples commandant + type)
            hurt = np.bincount(cell[who == g], weights=zw[who == g], minlength=n_cells)[mc]
            on = hurt > 0
            n = int(on.sum())
            out.append((mons[on], np.full(n, g // sc.N_SRC), np.full(n, g % sc.N_SRC), hurt[on]))
        return out

    def _other_parts(self, spelled: np.ndarray) -> list[tuple]:
        """Dégâts de ce pas qui ne sont pas des coups de soldats : sorts et compétences, tours, vampires (comptés
        avec le héros qui les relève)."""
        t, by, raw = self._bites
        out = [(t, by, np.full(len(t), HERO), raw)]
        cast = spelled[self.spell_src[spelled] >= 0]
        left = self.spell_dmg[cast]
        if self._tower_hits is not None:
            t, by, raw = self._tower_hits
            out.append((t, by, np.full(len(t), sc.TOWER_SRC), raw))
            left = left - np.bincount(t, weights=raw, minlength=CAP)[cast]
        out.append((cast, self.spell_src[cast] // sc.N_SRC, self.spell_src[cast] % sc.N_SRC, left))
        return out

    def _vampire_kills(self, bitten: tuple[np.ndarray, np.ndarray], atk: np.ndarray, s_target: np.ndarray,
                       dead: np.ndarray) -> None:
        """Monstres achevés par les SEULS vampires : or et XP à leur commandant (sinon déjà comptés)."""
        hurt, by = bitten
        if not len(hurt):
            return
        hurt, first = np.unique(hurt, return_index=True)
        k = dead[hurt] & (self.spell_by[hurt] < 0) & ~np.isin(hurt, s_target[atk])
        self._credit(hurt[k], by[first][k])

    def _hero_kills(self, cast: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        """Prévient chaque héros des monstres qui meurent à ce pas sous SES coups ou SES sorts (`cast` : lanceur du
        sort par unité, tours exclues), même si des soldats frappaient aussi."""
        for owner, h in enumerate(self.heroes):
            counts = h.mechanic is not None and h.mechanic.counts_kills
            if not counts and not self.relics.has(owner, "chalice"):
                continue
            mine = cast == owner
            own_blows = h.mechanic is not None and h.mechanic.own_blows
            if (u := self.hero_unit(owner)) >= 0 and s_target[u] >= 0 and not own_blows:
                mine[s_target[u]] = True
            units = np.flatnonzero(mine & dead & (self.team == 1))
            self.relics.kills(owner, len(units))
            if counts and len(units):
                h.mechanic.on_kills(self, owner, units)

    def _move_vampires(self, vamp: np.ndarray, target: np.ndarray, mons: np.ndarray) -> None:
        """Chacun se rue tout droit sur le monstre le plus proche (choix refait toutes les VAMP_EVERY pas, ou dès que
        sa proie est morte)."""
        if not len(vamp):
            return
        g = self.v_goal[vamp]
        lost = (g < 0) | ~self.alive[np.maximum(g, 0)] | (self.team[np.maximum(g, 0)] != 1)
        new = np.flatnonzero(lost | ((self.tick + vamp) % VAMP_EVERY == 0))
        if len(new):
            if len(mons):
                v = vamp[new]
                d2 = ((self.x[v][:, None] - self.x[mons][None, :]) ** 2
                      + (self.y[v][:, None] - self.y[mons][None, :]) ** 2)
                g[new] = mons[np.argmin(d2, axis=1)]
            else:
                g[new] = -1
            self.v_goal[vamp] = g
        fight = (target >= 0) & self.alive[np.maximum(target, 0)]
        to = np.where(fight, target, g)
        has = to >= 0
        dx = np.where(has, self.x[np.maximum(to, 0)] - self.x[vamp], 0.0)
        dy = np.where(has, self.y[np.maximum(to, 0)] - self.y[vamp], 0.0)
        spd = np.where(fight, 0.0, self.ks[self.kind[vamp], SPEED] * self.slow[vamp]) / (np.hypot(dx, dy) + 1e-9)
        self.vx[vamp], self.vy[vamp] = dx * spd, dy * spd
        self.anim[vamp] = np.where(fight, ANIM_ATTACK, np.where(has, ANIM_WALK, ANIM_IDLE))
        self.face[vamp] = np.where(has, np.arctan2(dy, dx), self.face[vamp])

    def _flank_pressure(self, mons: np.ndarray, m_target: np.ndarray, dt: float) -> None:
        """Moral perdu par les régiments attaqués de flanc ou de dos : angle entre la face du régiment et la
        direction d'où vient le coup (0 = de face)."""
        hit = (m_target >= 0) & (self.team[np.maximum(m_target, 0)] == 0)      # (pas les ouvriers)
        if not hit.any():
            return
        m, t = mons[hit], m_target[hit]
        r = self.reg[t]
        a = np.abs((np.arctan2(self.y[m] - self.y[t], self.x[m] - self.x[t]) - self.reg_face[r] + np.pi)
                   % (2 * np.pi) - np.pi)
        w = np.where(a > 2 * np.pi / 3, MORALE_REAR, np.where(a > np.pi / 3, MORALE_FLANK, 0.0)) * dt
        w *= FORM_FLANK[self.reg_form[r]]                 # carré : face partout ; coin, colonne : flancs fragiles
        drain = (np.bincount(r, weights=w, minlength=len(self.reg_state)) * MORALE_TAKEN[self.reg_kind]
                 * self._morale_factor() * self.f_flank)
        self.reg_morale -= drain
        self.reg_loss[:, 1] += drain

    # ------------------------------------------------------------------ identités de faction (17/12/2026)
    def _morale_factor(self) -> np.ndarray:
        """Multiplicateur du moral PERDU par chaque régiment (morts, flanc, panique) : facteur des règles de faction
        (`f_morale` : nains au 3e cran, fureur des orcs, liens du Royaume…)."""
        return self.f_morale

    def _guard_mult(self, m: np.ndarray, t: np.ndarray) -> np.ndarray:
        """Dégâts reçus par le soldat `t` des coups du monstre `m`, selon la formation de son régiment (tortue :
        aucun tir de face, tirs de côté ou de dos x 0,5, coups de mêlée x 0,6 ; 1 pour les autres formations)."""
        r = self.reg[t]
        form = self.reg_form[r]
        shot = self.ks[self.kind[m], REACH] >= 60
        ang = np.abs((np.arctan2(self.y[m] - self.y[t], self.x[m] - self.x[t]) - self.reg_face[r] + np.pi)
                     % (2 * np.pi) - np.pi)
        mult = np.where(shot, np.where(ang < np.pi / 2, FORM_SHOT_FRONT[form], FORM_SHOT_BACK[form]), FORM_TAKEN[form])
        return np.where(self.team[t] == 0, mult, 1.0)          # (un ouvrier n'a pas de formation)


    def _update_waver(self, dt: float, line: np.ndarray, zero: np.ndarray) -> np.ndarray:
        """Régiments chancelants : ceux qui tombent à 0 de moral commencent, les autres reculent, sont sauvés ou
        se débandent. Renvoie le masque de ceux qui se débandent maintenant (une poignée à la fois : boucle)."""
        self.reg_saved = np.maximum(self.reg_saved - dt, 0.0)
        self.reg_waver[~line | (self.reg_alive == 0)] = 0.0
        on = self.reg_waver > 0
        broke = zero & ~on & (self.reg_saved > 0)
        new = zero & ~on & ~broke & (self.reg_alive > 0)
        self.reg_waver[new] = WAVER_TIME
        self.reg_morale[new] = 0.0
        for r in np.flatnonzero(new):
            self._waver_msg(int(r), "start")
        if not on.any():
            return broke
        self.reg_morale[on] = np.maximum(self.reg_morale[on], 0.0)
        self.reg_waver[on] -= dt
        units = self._hero_units()
        solid = line & ~self.reg_hero & (self.reg_alive > 0) & (self.reg_waver <= 0) & ~zero
        for r in np.flatnonzero(on):
            self._recoil(int(r), dt)
            if self.reg_waver[r] > WAVER_TIME - WAVER_MIN:
                continue
            how, by = self._rescuer(int(r), units, solid)
            if how >= 0:
                self.reg_waver[r] = 0.0
                self.reg_saved[r] = WAVER_AGAIN
                self.reg_morale[r] = min(self.reg_max_morale[r], max(self.reg_morale[r], WAVER_MORALE))
                self.reg_loss[r] = 0.0
                if how == 0:
                    self.aug.rescued(int(r), by)
                self.aid_reg(int(r), "surge", SURGE_TIME, SURGE_ATK, SURGE_TAKEN)
                if by >= 0:
                    self.waver_saves[by, how] += 1
                self._waver_msg(int(r), "saved", how=("hero", "rally", "cover")[how], by=by)
            elif self.reg_waver[r] <= 0:
                self.reg_waver[r] = 0.0
                broke[r] = True
        return broke

    def _waver_msg(self, r: int, stage: str, **more) -> None:
        self.emit_fx({"t": "waver", "stage": stage, "reg": r, "owner": int(self.reg_owner[r]),
                      "kind": MIXED if self.reg_mixed[r] else int(self.reg_kind[r]),
                      "x": round(float(self.reg_cx[r])), "y": round(float(self.reg_cy[r])), **more})

    def _recoil(self, r: int, dt: float) -> None:
        """Recul lent vers le QG, face à l'ennemi. À l'arrêt, sa place recule avec lui ; en marche, son ordre attend."""
        cx, cy = float(self.reg_cx[r]), float(self.reg_cy[r])
        d = math.hypot(self.bx - cx, self.by - cy)
        if d < HERO_SPAWN_R:
            return
        nx, ny = cx + (self.bx - cx) / d * WAVER_SPEED * dt, cy + (self.by - cy) / d * WAVER_SPEED * dt
        if self.blocked[min(int(nx // CELL), self.cols - 1), min(int(ny // CELL), self.rows - 1)]:
            return
        self.reg_cx[r], self.reg_cy[r] = nx, ny
        if not self.reg_moving[r]:
            self.reg_tx[r], self.reg_ty[r] = nx, ny

    def rescue_r(self, owner: int) -> float:
        """Distance (px) à laquelle ce héros sauve un régiment chancelant."""
        mech = self.heroes[owner].mechanic
        return mech.rescue_r if mech is not None and mech.rescue_r else WAVER_HERO_R

    def _rescuer(self, r: int, units: np.ndarray, solid: np.ndarray) -> tuple[int, int]:
        """Qui sauve le régiment chancelant `r` : (0 héros / 1 moral rendu / 2 relève devant lui, sauveur ou -1
        s'il est inconnu) ; (-1, -1) = personne."""
        cx, cy = float(self.reg_cx[r]), float(self.reg_cy[r])
        near = [(math.hypot(self.x[u] - cx, self.y[u] - cy) - self.rescue_r(o), o)
                for o, u in enumerate(units) if u >= 0]
        if near and min(near)[0] <= 0:
            return 0, min(near)[1]
        if self.reg_morale[r] >= WAVER_RALLY:
            return 1, -1
        dx, dy = self.reg_cx - cx, self.reg_cy - cy
        d = np.hypot(dx, dy)
        ahead = dx * math.cos(self.reg_face[r]) + dy * math.sin(self.reg_face[r])
        front = np.flatnonzero(solid & (d <= WAVER_COVER_R) & (ahead > 0.7 * d) & (d > 0))
        if len(front):
            return 2, int(self.reg_owner[front[np.argmin(d[front])]])
        return -1, -1

    def _on_rout(self, broke: np.ndarray) -> None:
        """Des régiments viennent de se débander : la raison est notée (fil d'événements) et leurs voisins
        paniquent (une seule fois par déroute)."""
        for r in broke:
            self.scores.routs[self.reg_owner[r]] += 1
            self.events.append({"tick": self.tick, "owner": int(self.reg_owner[r]),
                                "kind": MIXED if self.reg_mixed[r] else int(self.reg_kind[r]),
                                "reason": CAUSES[int(np.argmax(self.reg_loss[r]))]})
            near = ((self.reg_state == REG_LINE) & (self.reg_alive > 0) & ~self.reg_hero     # le héros ne panique pas
                    & (np.hypot(self.reg_cx - self.reg_cx[r], self.reg_cy - self.reg_cy[r]) < PANIC_R))
            hit = PANIC_HIT * np.where(self.reg_mixed, 1.5, 1.0) * near * self._morale_factor()
            self.reg_morale -= hit
            self.reg_loss[:, 2] += hit
        del self.events[:-20]

    def _update_charges(self, dt: float, sold: np.ndarray) -> None:
        """Charge : un régiment de mêlée qui marche depuis CHARGE_RUN s (ou s'est arrêté il y a moins de
        CHARGE_GRACE s) et touche la horde frappe x CHARGE_MULT pendant CHARGE_TIME s et gagne du moral."""
        self.reg_loss *= math.exp(-dt / CAUSE_MEMORY)
        line = self.reg_state == REG_LINE
        moving = line & self.reg_moving
        self.reg_run = np.where(moving, self.reg_run + dt, self.reg_run)
        self.reg_idle = np.where(moving, 0.0, self.reg_idle + dt)
        self.reg_run[(self.reg_idle > CHARGE_GRACE) | ~line] = 0.0
        self.reg_charge = np.maximum(0.0, self.reg_charge - dt)
        fighting = getattr(self, "_contact", np.zeros(len(self.reg_state), dtype=bool))
        go = (line & fighting & (self.reg_run >= CHARGE_RUN) & (self.ks[self.reg_kind, REACH] < 60)
              & (FORM_CHARGE[self.reg_form] > 0))         # un carré ne charge pas
        self.reg_charge[go] = CHARGE_TIME + self.aug.charge_time(go)
        self.reg_morale[go] = np.minimum(self.reg_max_morale[go], self.reg_morale[go] + CHARGE_MORALE)
        self.reg_run[go] = 0.0

    def _update_waves(self, dt: float, n_mons: int) -> None:
        """Déroulé de la partie : pause -> vague -> pause … ; QG à 0 PV = défaite, dernière vague tenue = victoire ;
        après l'écran de fin, nouvelle partie (les joueurs gardent leur commandant)."""
        if self.phase in (PHASE_WON, PHASE_LOST):
            if not self.s.lobby:                           # sans salon : nouvelle partie automatique
                self.timer -= dt
                if self.timer <= 0:
                    self.restart()
            return
        if self.base_hp <= 0:
            self.phase, self.timer = PHASE_LOST, END_PAUSE
            self._finish(won=False)
            self._revive_heroes()
            return
        if self.phase == PHASE_PAUSE:
            self.timer -= dt
            if not self.aug.waiting():                     # tout le monde a choisi : la pause redevient normale
                self.aug.settle()                          # (un joueur a pu partir sans répondre)
                self.timer = min(self.timer, max(FIRST_PAUSE, self.long_pause, WAVE_PAUSE + self.aug.pause_bonus()))
            if self.timer <= 0:
                self.aug.settle(force=True)
                self.aug.breath[:] = True
                self.wave += 1
                self.long_pause = 0.0
                if self.endless:
                    self._grow()
                if self.roster_wave != self.wave:              # (vague changée à la main : tests, outils)
                    self._draw_roster(self.wave)
                self.wave_base, self.wave_queue = self.next_base.copy(), list(self.next_queue)
                self.wave_left = int(self.wave_base.sum())
                self.phase, self.wave_tail = PHASE_WAVE, 0.0
                self.focus = self.next_focus
                self.nests.wave_start(self.wave)
                self.champions.wave_start()
            return
        if self.wave_left == 0:
            self.wave_tail += dt
        self.champions.release()
        if (self.wave_left > 0 or self.wave_queue) and self.tick % 10 == 0:
            n = min(self.wave_left, WAVE_BURST, self.s.monsters - n_mons)
            if n > 0:
                self._release(n)
                self.wave_left -= n
            if self.wave_queue:                   # les spéciaux sortent par paquets répartis sur la vague, boss d'abord
                take = len(self.wave_queue) if self.wave_left == 0 else math.ceil(
                    len(self.wave_queue) * WAVE_BURST / max(self.wave_left, WAVE_BURST))
                take = dk.Dark.whole(self.wave_queue, take)
                for si in dict.fromkeys(s for _, s in self.wave_queue[:take]):
                    self._spawn_monsters(0, [k for k, s in self.wave_queue[:take] if s == si], si)
                del self.wave_queue[:take]
        elif (self.wave_left == 0 and not self.wave_queue and not self.nests.pending() and not self.champions.due
              and (n_mons == 0 or (self.wave_tail > WAVE_TIMEOUT and not self._final_boss_alive()))):
            self.reg_xp[self.reg_met & (self.reg_state == REG_LINE)] += vet.wave_xp(self.wave) * self.aug.xp_mult()[
                self.reg_owner[self.reg_met & (self.reg_state == REG_LINE)]]
            self.reg_met[:] = False
            self.scores.wave_done()
            if self.wave >= self.s.waves and not self.endless:
                self.phase, self.timer = PHASE_WON, END_PAUSE
                self._finish(won=True)
            else:
                if self.endless:
                    self._report(won=False, held=True)
                self._rest()
            self._revive_heroes()                           # vague tenue : les héros tombés reviennent tout de suite

    def _horde(self) -> np.ndarray:
        """Monstres vivants de la vague (ver sous terre compris) : ni les nids, ni leurs gardes."""
        return self._foes() & (self.nests.guard < 0)

    def _foes(self) -> np.ndarray:
        """Tous les monstres vivants, ver sous terre compris (`team == 1` : ceux qu'on peut viser)."""
        return self.alive & ((self.team == 1) | (self.team == UNDER))

    def _waiting(self) -> int:
        """Monstres de la vague qui n'attendent que de sortir, hors `wave_left` et `wave_queue`."""
        return self.nests.pending() + len(self.champions.due)

    def wave_size(self, wave: int) -> int:
        return wave_plan(wave, self.s.difficulty * self.aug.wave_size(), self.s.mobs)[1]

    def least_reach(self, r: int) -> float:
        return float(MIN_REACH[self.reg_kind[r]])

    @property
    def night(self) -> bool:
        """Il fait nuit (une horde sans fin n'a pas d'heure) : monstres NIGHT_SPEED plus rapides, or x NIGHT_GOLD."""
        return self.s.waves > 0 and is_night(self.day_t)

    @property
    def night_gold(self) -> float:
        return NIGHT_GOLD if self.night else 1.0

    def _update_day(self) -> None:
        """Fait avancer l'heure (content/daytime.py) : compte à rebours d'une pause, ou part éliminée de la vague (elle
        ne recule jamais, même quand un boss se divise). Figée une fois la partie finie."""
        if self.phase == PHASE_PAUSE:
            self.day_t = clock(self.wave + 1, 1.0 - self.timer / self.pause_total, pause=True)
        elif self.phase == PHASE_WAVE:
            on_field = int(np.count_nonzero(self._horde())) + self._waiting()   # la bouffée de ce pas comprise
            left = self.wave_left + len(self.wave_queue) + on_field
            if self.day_wave != self.wave:
                self.day_wave, self.day_total, self.day_p = self.wave, max(1, left), 0.0
            self.day_p = max(self.day_p, 1.0 - left / self.day_total)
            self.day_t = clock(self.wave, self.day_p, pause=False)

    def _draw_roster(self, wave: int) -> None:
        """Tire la composition exacte de la vague `wave` : combien de monstres de chaque type par arrivée. Chaque
        monstre sort de l'arrivée principale (WAVE_FOCUS) ou de n'importe laquelle, comme les bouffées d'avant."""
        n = len(self.map.spawns)
        if self.endless and wave not in self.boss_waves:
            last = self.boss_waves.get(max((k for k in self.boss_waves if k < wave), default=0), ())
            if boss := el.draw(self.boss_rng, wave, last):
                self.boss_waves[wave] = boss
        _, count, w = wave_plan(wave, self.s.difficulty * self.aug.wave_size(), self.s.mobs)
        kinds = np.floor(w * count).astype(np.int64)
        for i in np.argsort(kinds - w * count, kind="stable")[:count - int(kinds.sum())]:   # plus grands restes
            kinds[i] += 1
        share = np.full(n, (1 - WAVE_FOCUS) / n if self.next_focus >= 0 else 1 / n)
        if self.next_focus >= 0:
            share[self.next_focus] += WAVE_FOCUS
        self.next_base = np.stack([self.focus_rng.multinomial(k, share) for k in kinds], axis=1)
        special = wave_special(wave, self.s.difficulty * self.aug.wave_size(), self.boss_waves, self.s.mobs)
        where = dk.Dark.together(special, self.focus_rng.choice(n, size=len(special), p=share).tolist())
        self.next_queue = list(zip(special, where, strict=True))
        self.champions.draw(wave, share)
        self.roster_wave = wave

    def _release(self, n: int) -> None:
        """Lâche n monstres de la composition tirée : une bouffée sort d'une arrivée (d'autant plus souvent qu'il lui en
        reste), complétée par une autre si elle s'épuise."""
        while n > 0 and (left := self.wave_base.sum(axis=1)).any():
            si = int(self.rng.choice(len(left), p=left / left.sum()))
            k = min(n, int(left[si]))
            out = self.rng.multivariate_hypergeometric(self.wave_base[si], k)
            self.wave_base[si] -= out
            self._spawn_monsters(0, np.repeat(np.arange(RAT, RAT + 4), out).tolist(), si)
            n -= k

    def _dir_name(self, x: float, y: float) -> str:
        """Direction d'un point vu du QG (« le nord-ouest »…)."""
        a = math.atan2(y - self.by, x - self.bx)                # y vers le bas : +pi/2 = sud
        names = ("l'est", "le sud-est", "le sud", "le sud-ouest", "l'ouest", "le nord-ouest", "le nord", "le nord-est")
        return names[round(a / (math.pi / 4)) % 8]

    def incoming_state(self) -> list[dict]:
        """Annonce de la prochaine vague (pendant la pause seulement) : par arrivée utilisée, sa position, sa direction
        vue du QG et les monstres qui en sortiront, [[type, nombre], …], boss d'abord puis les plus nombreux."""
        if self.phase != PHASE_PAUSE or not self.s.waves or self.roster_wave != self.wave + 1:
            return []
        out = []
        for si, (sx, sy, *_) in enumerate(self.map.spawns):
            n = np.zeros(NK, dtype=np.int64)
            n[RAT:RAT + 4] = self.next_base[si]
            for k, s in self.next_queue:
                n[k] += s == si
            kinds = sorted(np.flatnonzero(n).tolist(), key=lambda k: (not IS_BOSS[k], -n[k]))
            if kinds or any(c[2] == si for c in self.champions.next):
                out.append({"spawn": si, "x": sx, "y": sy, "dir": self._dir_name(sx, sy),
                            "main": si == self.next_focus, "n": [[k, int(n[k])] for k in kinds],
                            "champs": [[k, t] for k, t, at in self.champions.next if at == si]})
        return out

    def _pick_focus(self) -> None:
        """Prépare la PROCHAINE vague : son arrivée principale (_pick_side), puis sa composition (_draw_roster)."""
        self._pick_side()
        if self.s.waves:
            self._draw_roster(self.wave + 1)

    def _pick_side(self) -> None:
        """Arrivée principale de la PROCHAINE vague : au hasard, jamais la même que la vague qui vient de passer (s'il
        y a plusieurs arrivées). Seulement en partie à vagues."""
        n = len(self.map.spawns)
        if not self.s.waves or n == 0:
            self.next_focus = -1
            return
        if n == 1:
            self.next_focus = 0
            return
        prev = self.focus if self.focus >= 0 else self.next_focus
        pick = int(self.focus_rng.integers(0, n - 1 if prev >= 0 else n))
        self.next_focus = pick + (prev >= 0 and pick >= prev)

    def focus_state(self) -> dict | None:
        """Côté attaqué en priorité (vague en cours, ou prochaine vague pendant la pause) : arrivée, position et
        direction vue du QG (« nord-ouest »…). None hors vagues."""
        i = self.focus if self.phase == PHASE_WAVE else self.next_focus if self.phase == PHASE_PAUSE else -1
        if i < 0:
            return None
        sx, sy = self.map.spawns[i][:2]
        return {"spawn": i, "x": sx, "y": sy, "dir": self._dir_name(sx, sy)}

    def _finish(self, won: bool) -> None:
        """Fin de partie : bilan par commandant tenu par un joueur (pour les profils, voir main.py / accounts.py)."""
        self._report(won)
        self.journals.append(self.scores.journal("won" if won else "endless" if self.endless else "lost"))

    def _report(self, won: bool, held: bool = False) -> None:
        """Ce que les profils doivent inscrire. Partie continuée : à la fin de CHAQUE vague (`held`), pour ne rien
        perdre si elle est interrompue ; `extra` = ne pas la compter comme une partie de plus."""
        total = {o: int(round(self.scores.kills[o].sum())) for o in self.humans}
        self.result = {"won": won, "wave": self.wave, "extra": self.endless, "held": held,
                       "players": max(1, len(self.scores.seen | set(self.humans))),
                       "ranked": el.ranked(self.params_values()),
                       "kills": {o: k - self.told.get(o, 0) for o, k in total.items()}}
        self.told.update(total)

    def pop_result(self) -> dict | None:
        """Le bilan de la partie qui vient de finir, une seule fois (None sinon)."""
        result, self.result = self.result, None
        return result

    def restart(self) -> None:
        """Nouvelle partie sur place : tout est remis à zéro sauf les joueurs (et le compteur de pas, pour le réseau :
        le snapshot suivant renvoie toutes les unités comme nouvelles)."""
        if self.phase in (PHASE_PAUSE, PHASE_WAVE) and self.wave > 0:     # arrêtée en cours de route
            self.journals.append(self.scores.journal("stopped"))
        humans, tick, games = self.humans, self.tick, self.games + 1
        self.s = replace(self.s, seed=self.s.seed + 1)
        self.__init__(self.s)
        self.humans, self.tick, self.games = humans, tick, games

    def set_map(self, owner: int, map_id: str) -> bool:
        """Un joueur assis change la carte pendant le salon : nouvelle partie sur cette carte (mêmes joueurs, mêmes
        factions). Refusé hors salon ou pour une carte inconnue / déjà choisie."""
        if self.phase != PHASE_LOBBY or owner not in self.humans or map_id == self.map.id:
            return False
        try:
            load_map(map_id)
        except ValueError:
            return False
        self.s = replace(self.s, map=map_id, factions=tuple(self.faction))
        self.restart()
        return True

    def params_values(self) -> dict[str, float]:
        """Paramètres de partie en cours (réglés au salon)."""
        return {k: getattr(self.s, k) for k in PARAM_LIMITS}

    def set_params(self, owner: int, values: dict) -> bool:
        """Un joueur assis règle les paramètres de partie pendant le salon (bornes dans PARAM_LIMITS) : nouvelle
        partie avec ces réglages (mêmes joueurs, factions, carte). Valeurs hors bornes ramenées dans les bornes."""
        if self.phase != PHASE_LOBBY or owner not in self.humans:
            return False
        new = {k: min(PARAM_LIMITS[k][1], max(PARAM_LIMITS[k][0], float(v))) for k, v in values.items()
               if k in PARAM_LIMITS}
        if not new or all(abs(getattr(self.s, k) - v) < 1e-9 for k, v in new.items()):
            return False
        self.s = replace(self.s, factions=tuple(self.faction), **new)
        self.restart()
        return True

    def game_state(self) -> dict:
        """État de la partie, commun à tous (JSON) : phase, vague, pause restante, PV du QG, bilan."""
        n = max(1, self.wave if self.phase != PHASE_PAUSE else self.wave + 1)
        size = self.s.difficulty * self.aug.wave_size()
        name, count, _ = wave_plan(n, size, self.s.mobs)
        # tous les monstres de la vague
        count += self.nests.extra(n) + self.champions.count + len(wave_special(n, size, self.boss_waves,
                                                                                        self.s.mobs))
        here = np.bincount(self.kind[self._foes()], minlength=NK)   # vivants par type
        alive = int(self._horde().sum()) + self._waiting()
        return {"t": "game", "phase": self.phase, "wave": self.wave, "waves": self.s.waves,
                "endless": self.endless_state(n),
                "next": [name, count], "timer": round(max(0.0, self.timer), 1),
                "left": self.wave_left + len(self.wave_queue) + alive, "hq": round(self.base_hp), "hq_max": BASE_HP,
                "kills": self.kills, "lost": self.regs_lost, "leaks": self.leaks, "games": self.games,
                "tick": self.tick, "tick_rate": TICK_RATE, "events": self.events[-6:],
                "day": round(self.day_t, 4),
                "heroes": self.heroes_state(), "map": self.map.id, "buffs": self.buffs_state(),
                "gauges": self.gauges_state(),
                "levels": {int(r): [int(self.reg_lvl[r]), vet.progress(float(self.reg_xp[r]))] for r in
                           np.flatnonzero((self.reg_state == REG_LINE) & (self.reg_xp > 0))},
                "waver": {int(r): round(float(self.reg_waver[r]), 1) for r in np.flatnonzero(self.reg_waver > 0)},
                **{k: v for rule in self.rules.values() for k, v in rule.state().items()},
                "bosses": self.bosses_state(),
                "final": list(set(self.boss_waves.get(self.wave, ()))) if 0 < self.s.waves <= self.wave else [],
                "focus": self.focus_state(),
                "incoming": self.incoming_state(), "present": np.flatnonzero((here > 0) & IS_MONSTER).tolist(),
                "marks": self.marks_state(), "augs": self.aug.state(),
                "creep": self.nests.creep_state(),
                "nests": self.nests.state(), "champs": self.champions.state(), "mobs": self.mobs.state_for_client(),
                "blocks": self.dark.state_for_client(),
                "lich": self.liches.state(), "dragon": self.dragons.state(),
                "relics": self.relics.state()}


    def endless_state(self, wave: int) -> dict | None:
        """Partie continuée : force des monstres de cette vague (ou de la prochaine, pendant la pause)."""
        if not self.endless:
            return None
        hp, dps = el.growth(wave, self.s.waves)
        return {"hp": round(hp, 2), "dps": round(dps, 2)}

    def marks_state(self) -> list:
        """Position actuelle des MARQUES de boss (elles bougent) : [[numéro de l'attaque, x, y], …]."""
        return [[a["id"], round(a["x"]), round(a["y"])] for a in self.aoes if a["reg"] >= 0]

    def bosses_state(self) -> list:
        """Boss vivants (barre de vie publique) : [[type, % de PV], …], les plus abîmés d'abord ; 3e valeur 1 : il est
        sous terre, rien ne le touche."""
        idx = np.flatnonzero(self._foes() & IS_BOSS[self.kind])
        out = [[int(self.kind[i]), max(1, math.ceil(100 * float(self.hp[i]) / self.ks[self.kind[i], HP]))]
               + [1] * int(self.team[i] == UNDER) for i in idx]
        return sorted(out, key=lambda b: b[1])
    def buffs_state(self) -> dict:
        """Effets en cours, visibles de tous (halo) : {id de régiment: [x attaque, x dégâts reçus, x vitesse,
        s de régénération restantes]}, effets reçus d'un autre régiment compris ; un régiment sans effet temporaire ni
        régénération n'y figure pas."""
        out = {int(r): [float(v) for v in self.reg_mul[r]] + [round(float(self.reg_regen_t[r]), 1)]
               for r in np.flatnonzero(((self.reg_buff > 0) | (self.reg_regen_t > 0)) & (self.reg_state != REG_EMPTY))}
        for (r, _), (_, *mul) in self.aids.items():
            if self.reg_state[r] == REG_LINE:
                b = out.setdefault(int(r), [1.0, 1.0, 1.0, 0.0])
                b[:3] = [round(u * v, 3) for u, v in zip(b, mul, strict=False)]
        return out

    def heroes_state(self) -> list[dict]:
        """État public des héros (barres de vie, compte à rebours) : un par commandant. `reg` = place de son
        régiment ; mort = `dead` et `respawn` (s restantes)."""
        units = self._hero_units()
        out = []
        for owner in range(OWNERS):
            r, u = int(self.hero_reg[owner]), int(units[owner])
            dead = u < 0
            h = self.heroes[owner]
            out.append({"owner": owner, "reg": r if self.reg_hero[r] else None,
                        "hp": 0 if dead else int(math.ceil(self.hp[u])), "hp_max": int(round(h.hp_max)),
                        "dead": dead, "respawn": round(max(0.0, float(self.hero_respawn[owner])), 1) if dead else 0,
                        "level": h.level, **(h.mechanic.public_state() if h.mechanic else {})})
        return out

    def _occupancy(self) -> np.ndarray:
        """Grille fine (OCELL px) des cases occupées par un soldat qui tient la ligne : un disque de rayon BLOCK_R
        autour de chacun. Avec 16 px entre soldats, les disques se chevauchent : la ligne est un mur continu.

        La grille a une bordure de _BR cases (pas de débordement possible) et s'écrit « à plat » : une seule
        addition d'indices par case du disque, sans np.clip (coûteux appelé des dizaines de fois par pas)."""
        occ = np.zeros((self.ocols + 2 * _BR) * (self.orows + 2 * _BR), dtype=bool)
        sold = np.flatnonzero(self.alive & (self.team == 0))
        hold = sold[(self.reg_state[self.reg[sold]] != REG_ROUT) & ~self.u_fly[sold]]   # on passe sous un héros volant
        if len(hold):
            base = _occ_index(self.x[hold], self.y[hold], self.orows)
            for off in self.disc_flat:
                occ[base + off] = True
        return occ

    def _path_steer(self, mons, mx, my, fx, fy, fly, sold, work):
        """Cartes à chemins : direction de chaque monstre. Sur un chemin, il vise le point situé PATH_LOOK px devant
        lui sur le segment courant, décalé de son écart latéral ; au bout d'un segment il passe au suivant, au bout du
        dernier il quitte le chemin (puis carte fixe vers le QG, comme les monstres sans chemin). AGGRO : un soldat qui
        tient la ligne ou un ouvrier à moins de AGGRO_R px l'attire, tout droit s'il est en vue, sinon (falaise, rocher)
        en faisant le tour ; un monstre touché par un tir poursuit de même son tireur (_chase_steer) ; une
        fois la cible morte ou hors de portée il reprend son chemin là où il l'a laissé."""
        fx, fy = fx.copy(), fy.copy()
        seg = self.m_seg[mons]
        on = (seg >= 0) & ~fly
        if on.any():
            i = mons[on]
            px, py = mx[on], my[on]
            s = seg[on]
            S = self.segs
            t = (px - S[s, 0]) * S[s, 2] + (py - S[s, 1]) * S[s, 3]
            nxt = (t >= S[s, 4] - PATH_TURN) & (S[s, 7] == 0)
            s = np.where(nxt, s + 1, s)                       # un segment au plus par pas : c'est bien assez
            t = (px - S[s, 0]) * S[s, 2] + (py - S[s, 1]) * S[s, 3]
            done = (S[s, 7] > 0) & (t >= S[s, 4] - PATH_END)
            self.m_seg[i] = np.where(done, -1, s)
            tt = np.clip(t + PATH_LOOK, 0.0, S[s, 4])
            lane = self.m_lane[i] * S[s, 8]
            gx = S[s, 0] + S[s, 2] * tt + S[s, 5] * lane
            gy = S[s, 1] + S[s, 3] * tt + S[s, 6] * lane
            dx, dy = gx - px, gy - py
            n = np.hypot(dx, dy) + 1e-9
            # Point du chemin caché (il revient d'une poursuite, derrière un plateau ou un rocher) : carte fixe vers le
            # QG, qui le ramène par la rampe ou autour de l'obstacle
            side = (px - S[s, 0]) * S[s, 5] + (py - S[s, 1]) * S[s, 6]
            off = np.flatnonzero(np.abs(side - lane) > PATH_LOOK)     # (sur son couloir, il voit devant lui)
            done[off] |= _clear_part(self.blocked, px[off], py[off], gx[off], gy[off]) < 1.0
            fx[on] = np.where(done, fx[on], dx / n)
            fy[on] = np.where(done, fy[on], dy / n)
        # Aggro : soldats qui tiennent la ligne (pas les fuyards), puis ouvriers
        ground = np.flatnonzero(~fly & ~self.raiders.deaf(mons))
        if len(ground):
            g = mons[ground]
            hold = sold[self.reg_state[self.reg[sold]] != REG_ROUT]
            tgt = _nearest_in_reach(self.x, self.y, g, AGGRO_R, hold, AGGRO_CELL, self.w, self.h)
            angry = self.m_angry[g] > self.tick
            ax = np.where(tgt >= 0, self.x[np.maximum(tgt, 0)], np.nan)
            ay = np.where(tgt >= 0, self.y[np.maximum(tgt, 0)], np.nan)
            if len(work) and (tgt < 0).any():                 # personne d'armé à portée : un ouvrier fait l'affaire
                lone = np.flatnonzero(tgt < 0)
                prey = _nearest_in_reach(self.x, self.y, g[lone], AGGRO_R, work, AGGRO_CELL, self.w, self.h)
                lone, prey = lone[prey >= 0], prey[prey >= 0]
                ax[lone], ay[lone] = self.x[prey], self.y[prey]
            has = ~np.isnan(ax)
            if has.any():
                k = ground[has]
                px, py, qx, qy = mx[k], my[k], ax[has], ay[has]
                seen = _clear_part(self.blocked, px, py, qx, qy) >= 1.0
                hid = np.flatnonzero(has)[~seen]
                hid = hid[tgt[hid] >= 0]                      # soldat proche mais caché : il cherche un passage
                angry[hid] = True
                self._anger(g[hid], self._on_high(self.x[tgt[hid]], self.y[tgt[hid]]))
                angry[np.flatnonzero(has)[seen]] = False      # tout droit : pas de détour
                k, dx, dy = k[seen], (qx - px)[seen], (qy - py)[seen]
                n = np.hypot(dx, dy) + 1e-9
                fx[k], fy[k] = dx / n, dy / n
            want = np.zeros(len(mons), dtype=bool)
            want[ground[angry]] = True
            fx, fy = self._chase_steer(mons, mx, my, fx, fy, want, sold)
        return fx, fy

    def _on_high(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Quelles positions sont EN HAUT d'un plateau (une rampe ne compte pas) ou sur une muraille ?"""
        up = self.high[np.clip((x // CELL).astype(np.int64), 0, self.cols - 1),
                       np.clip((y // CELL).astype(np.int64), 0, self.rows - 1)]
        return up | (self.ramparts.at(x, y) == rmp.TOP) if self.ramparts.any else up

    def _tall(self) -> bool:
        """Y a-t-il des hauteurs sur le terrain (plateaux de la carte, murailles bâties) ?"""
        return self.has_high or self.ramparts.any

    def clear_view(self, x0: np.ndarray, y0: np.ndarray, x1: np.ndarray, y1: np.ndarray) -> np.ndarray:
        """Pour chaque trajet : ni rocher, ni falaise ?"""
        return _clear_part(self.blocked, x0, y0, x1, y1) >= 1.0

    def toward_hq(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Direction à pied vers le château, depuis ces points."""
        return _sample(self.bdx, self.bdy, x, y)

    def solid_at(self, x: float, y: float) -> bool:
        """Rocher, falaise, mur, palissade ou bord de la carte en ce point ?"""
        if not (2 <= x < self.w - 2 and 2 <= y < self.h - 2) or self.blocked[int(x // CELL), int(y // CELL)]:
            return True
        return bool(self.wall_occ[_occ_index(np.array([x]), np.array([y]), self.orows)][0])

    def on_wall(self, u: np.ndarray) -> np.ndarray:
        if not self.ramparts.any:
            return np.zeros(len(u), dtype=bool)
        return self.ramparts.at(self.x[u], self.y[u]) == rmp.TOP

    def wall_regs(self) -> np.ndarray:
        """Par régiment : son centre est-il sur une muraille ?"""
        if not self.ramparts.any:
            return np.zeros(len(self.reg_cx), dtype=bool)
        return self.ramparts.at(self.reg_cx, self.reg_cy) == rmp.TOP

    def _wall_shelter(self, mons: np.ndarray, m_target: np.ndarray, prey: np.ndarray) -> None:
        """La mêlée n'atteint personne par-dessus une muraille (ni en haut, ni derrière) : le monstre cherche
        une autre proie de son côté, sinon il frappera le mur ou en fera le tour. Appelé en DERNIER, après tout ce qui
        choisit une cible (provocation, boss…)."""
        ramp, stats = self.ramparts, self.ks[self.kind[mons]]
        k = np.flatnonzero((m_target >= 0) & (stats[:, REACH] <= 60) & (stats[:, FLY] <= 0))
        k = k[ramp.sheltered(mons[k], m_target[k])]
        if not len(k):
            return
        seg, _, perp = ramp.side(self.x[prey], self.y[prey])
        out = prey[(seg < 0) | (perp > rmp.TOP_OUT)]
        m_target[k] = _nearest_in_reach(self.x, self.y, mons[k], self.ks[self.kind[mons[k]], REACH], out, CELL,
                                        self.w, self.h)
        k = k[m_target[k] >= 0]
        m_target[k[ramp.sheltered(mons[k], m_target[k])]] = -1

    def _anger(self, m: np.ndarray, high: np.ndarray) -> None:
        """Les monstres `m` poursuivent leurs tireurs pendant CHASE_TIME ; `high` : le tireur est sur un plateau. Un tir
        d'en haut reste en mémoire : un régiment au sol plus proche ne fait pas oublier les tireurs du plateau."""
        m, high = m[self.nests.guard[m] < 0], high[self.nests.guard[m] < 0]     # (les gardes d'un nid ont leur règle)
        self.m_high[m[self.m_angry[m] <= self.tick]] = False
        self.m_high[m[high]] = True
        self.m_angry[m] = self.tick + CHASE_TIME * TICK_RATE

    def _chase_steer(self, mons, mx, my, fx, fy, want, sold):
        """Poursuite : les monstres `want` descendent une carte des distances à pied, même si cela les éloigne d'abord
        de leur cible ; au-delà de CHASE_R px à pied, ils renoncent (direction inchangée). Deux cartes : soldats et
        tours EN HAUTEUR pour ceux qu'un tir d'en haut a touchés ; vers tous les soldats en ligne pour les autres
        (cartes à chemins : sans chemins, la carte de flux fait déjà cela)."""
        fx, fy = fx.copy(), fy.copy()
        todo = want & self.m_high[mons]
        for n in (0, 1):
            if n:
                todo = want & self.paths_mode   # les autres, et ceux dont les tireurs d'en haut sont partis
            if not todo.any():
                self.chase[n] = None
                continue
            if self.chase[n] is None or self.tick % CHASE_EVERY == n * CHASE_EVERY // 2:
                self.chase[n] = self._chase_map(mx[todo], my[todo], sold, high_only=n == 0)
            if self.chase[n] is None:
                continue
            k = np.flatnonzero(todo)
            ok, dx, dy = self._descend(self.chase[n], mx[k], my[k])
            k = k[ok]
            fx[k], fy[k] = dx, dy
            want = want.copy()
            want[k] = False
        return fx, fy

    def _descend(self, chart: tuple, px: np.ndarray, py: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Direction à suivre sur une carte de poursuite (_chase_map) : (indices des points qui y sont à moins de
        CHASE_R à pied de la cible, dx, dy)."""
        c0, r0, size, dist, cdx, cdy = chart
        i, j = (px // size).astype(np.int64) - c0, (py // size).astype(np.int64) - r0
        k = np.flatnonzero((i >= 0) & (j >= 0) & (i < dist.shape[0]) & (j < dist.shape[1]))
        far = dist[i[k], j[k]]
        k = k[(far > 0) & (far <= CHASE_R / size * 2)]                         # (Dijkstra : 2 par case)
        scale = CELL / size
        dx, dy = _sample(cdx, cdy, (px[k] - c0 * size) * scale, (py[k] - r0 * size) * scale)
        ok = np.hypot(dx, dy) > 1e-6
        return k[ok], dx[ok], dy[ok]

    def _chase_map(self, px: np.ndarray, py: np.ndarray, sold: np.ndarray, high_only: bool) -> tuple | None:
        """Carte de poursuite (1re colonne, 1re ligne, taille de case, distances, dx, dy), limitée au rectangle qui
        contient poursuivants et cibles possibles (+ une marge pour le détour). Rectangle immense (poursuites
        aux deux bouts d'une grande carte) : cases de 64 px, 4 fois moins de calcul (falaises alignées sur 64 px)."""
        hold = sold[self.reg_state[self.reg[sold]] != REG_ROUT]
        sx, sy = self.x[hold], self.y[hold]
        if high_only:
            up = self._on_high(sx, sy)
            tw = np.flatnonzero((self.b_type == TOWER) & (self.b_prog >= 1.0))
            tw = tw[self._on_high(self.b_x[tw], self.b_y[tw])]
            sx, sy = np.r_[sx[up], self.b_x[tw]], np.r_[sy[up], self.b_y[tw]]
        x0, x1, y0, y1 = px.min(), px.max(), py.min(), py.max()
        near = (sx > x0 - CHASE_R) & (sx < x1 + CHASE_R) & (sy > y0 - CHASE_R) & (sy < y1 + CHASE_R)
        if not near.any():
            return None
        sx, sy = sx[near], sy[near]
        c0 = max(0, int((min(x0, sx.min()) - CHASE_R / 3) // CELL)) // 2 * 2
        c1 = min(self.cols, int((max(x1, sx.max()) + CHASE_R / 3) // CELL) + 1)
        r0 = max(0, int((min(y0, sy.min()) - CHASE_R / 3) // CELL)) // 2 * 2
        r1 = min(self.rows, int((max(y1, sy.max()) + CHASE_R / 3) // CELL) + 1)
        cost, size = self.chase_cost[c0:c1, r0:r1], CELL
        if cost.size > CHASE_CELLS:
            size, c0, r0 = CELL * 2, c0 // 2, r0 // 2
            pad = np.pad(cost, ((0, cost.shape[0] % 2), (0, cost.shape[1] % 2)), mode="edge")
            four = np.stack([pad[0::2, 0::2], pad[1::2, 0::2], pad[0::2, 1::2], pad[1::2, 1::2]])
            cost = np.where((four == 0).sum(axis=0) >= 2, 0, four.max(axis=0)).astype(cost.dtype, order="C")
        src = np.zeros(cost.shape, dtype=bool)
        src[(sx // size).astype(np.int64) - c0, (sy // size).astype(np.int64) - r0] = True
        return (c0, r0, size, *_flow_field(cost, src))

    def _around_cliffs(self, sold, r, rout, sx, sy, gx, gy):
        """Soldats et falaises. 1. Une place qui tomberait de l'autre côté d'une falaise (vue du centre du régiment) est
        RABATTUE au bord : le régiment reste ensemble, en haut ou en bas, et se resserre sur la rampe. 2. Un soldat
        séparé de sa place par une falaise ne pousse pas contre elle : il suit une petite carte de flux vers le centre
        de son régiment (par la rampe). Renvoie les places et (masque, dx, dy) des soldats guidés, ou None."""
        cx, cy = self.reg_cx[r], self.reg_cy[r]
        near = np.zeros(len(self.reg_state), dtype=bool)      # régiments dont le centre est près d'un plateau
        for p in self.map.plateaus:
            near |= np.hypot(np.maximum(np.maximum(p.x - self.reg_cx, self.reg_cx - p.x - p.w), 0),
                             np.maximum(np.maximum(p.y - self.reg_cy, self.reg_cy - p.y - p.h), 0)) < 700
        ramp = self.ramparts
        ramp.climb[:] = False
        if ramp.any:
            near |= ramp.near(self.reg_cx, self.reg_cy, 500.0)
        k = np.flatnonzero(~rout & ~self.u_fly[sold] & ~self.reg_climb[r]
                           & (near[r] | (np.hypot(gx - sx, gy - sy) > 150)))
        self.reg_lag[:] = False
        if not len(k):
            self.reg_guide.clear()
            return gx, gy, None
        part = np.minimum(_clear_part(self.cliff, cx[k], cy[k], gx[k], gy[k]), ramp.part(cx[k], cy[k], gx[k], gy[k]))
        gx, gy = gx.copy(), gy.copy()
        gx[k] = cx[k] + (gx[k] - cx[k]) * part
        gy[k] = cy[k] + (gy[k] - cy[k]) * part
        lost = k[(_clear_part(self.cliff, sx[k], sy[k], gx[k], gy[k]) < 1.0)
                 | (ramp.part(sx[k], sy[k], gx[k], gy[k]) < 1.0)]
        lost_n = np.bincount(r[lost], minlength=len(self.reg_state))
        self.reg_lag = lost_n > 0.25 * np.maximum(self.reg_alive, 1)
        for q in [q for q in self.reg_guide if not lost_n[q]]:
            del self.reg_guide[q]
        if not len(lost):
            return gx, gy, None
        mask, dx, dy = np.zeros(len(sold), dtype=bool), np.zeros(len(sold)), np.zeros(len(sold))
        for q in np.flatnonzero(lost_n):                      # quelques régiments au pied d'une rampe : boucle courte
            i = lost[r[lost] == q]
            old = self.reg_guide.get(q)
            if old is None or self.tick >= old[0]:
                m = 20                                        # cases de marge : la place de faire le tour du plateau
                xs, ys = np.r_[sx[i], self.reg_cx[q]] // CELL, np.r_[sy[i], self.reg_cy[q]] // CELL
                c0, c1 = max(0, int(xs.min()) - m), min(self.cols, int(xs.max()) + m + 1)
                r0, r1 = max(0, int(ys.min()) - m), min(self.rows, int(ys.max()) + m + 1)
                for p in self.map.plateaus:                   # plateau entamé : en entier (sa rampe peut être loin)
                    a0, a1 = int(p.x // CELL), int((p.x + p.w) // CELL)
                    b0, b1 = int(p.y // CELL), int((p.y + p.h) // CELL)
                    if a0 < c1 and a1 > c0 and b0 < r1 and b1 > r0:
                        c0, c1 = max(0, min(c0, a0 - 6)), min(self.cols, max(c1, a1 + 6))
                        r0, r1 = max(0, min(r0, b0 - 6)), min(self.rows, max(r1, b1 + 6))
                ox, oy, cost = float(self.reg_cx[q]), float(self.reg_cy[q]), self.base_cost
                if ramp.any:                                  # murs du voisinage en entier : la porte peut être loin
                    wi, wj = np.nonzero(ramp.cells)
                    for _ in range(2):
                        by = (wi >= c0) & (wi < c1) & (wj >= r0) & (wj < r1)
                        if by.any():
                            c0, r0 = max(0, min(c0, int(wi[by].min()) - 4)), max(0, min(r0, int(wj[by].min()) - 4))
                            c1 = min(self.cols, max(c1, int(wi[by].max()) + 5))
                            r1 = min(self.rows, max(r1, int(wj[by].max()) + 5))
                    ox, oy = ramp.off(ox, oy)
                    cost = np.where(ramp.cells, 0, cost).astype(np.int8)
                src = np.zeros((c1 - c0, r1 - r0), dtype=bool)
                src[min(max(min(int(ox // CELL), self.cols - 1) - c0, 0), c1 - c0 - 1),
                    min(max(min(int(oy // CELL), self.rows - 1) - r0, 0), r1 - r0 - 1)] = True
                far, ux, uy = _flow_field(np.ascontiguousarray(cost[c0:c1, r0:r1]), src)
                old = self.reg_guide[q] = (self.tick + 10 + q % 10, c0, r0, ux, uy, far)
            _, c0, r0, ux, uy, far = old
            vx, vy = _sample(ux, uy, sx[i] - c0 * CELL, sy[i] - r0 * CELL)
            n = np.hypot(vx, vy)
            mask[i] = n > 1e-6
            dx[i], dy[i] = vx / np.maximum(n, 1e-6), vy / np.maximum(n, 1e-6)
            if ramp.any:
                on = ramp.cells[np.clip((sx[i] // CELL).astype(np.int64), 0, self.cols - 1),
                                np.clip((sy[i] // CELL).astype(np.int64), 0, self.rows - 1)]
                if on.any():                                  # contre un mur (ou dessus) : d'abord s'en écarter
                    seg, _, perp = ramp.side(sx[i[on]], sy[i[on]])
                    _, _, wx, wy = ramp._axes(np.maximum(seg, 0))
                    way = np.where(perp > rmp.TOP_OUT + 4, 1.0, -1.0)
                    dx[i[on]], dy[i[on]], mask[i[on]] = wx * way, wy * way, True
                h, wx, wy = ramp.skirt(sx[i], sy[i], partial(_far_at, far, c0, r0))
                dx[i[h]], dy[i[h]], mask[i[h]] = wx, wy, True
                stuck = i[~mask[i]]                           # aucun passage : un soldat IA prend une échelle
                if len(stuck) and int(self.reg_owner[q]) not in self.humans:
                    ramp.climb[sold[stuck]] = True
        return gx, gy, (mask, dx, dy)

    def _off_cliff(self, x: float, y: float) -> tuple[float, float]:
        """Point d'arrivée d'un ordre : sur une falaise, il est ramené EN HAUT, au bord (placer des tireurs au bord du
        plateau est l'usage normal ; jamais au pied). Jumeau du client : plateau.js offCliff."""
        i, j = min(int(x // CELL), self.cols - 1), min(int(y // CELL), self.rows - 1)
        if self.cliff[i, j]:
            for p in self.map.plateaus:
                if p.x <= x < p.x + p.w and p.y <= y < p.y + p.h:
                    m = CLIFF + CELL / 2
                    return min(max(x, p.x + m), p.x + p.w - m), min(max(y, p.y + m), p.y + p.h - m)
        return x, y

    def _update_flow(self, sold: np.ndarray, work: np.ndarray) -> None:
        """Recalcule la carte de la horde : elle vise le QG, les soldats qui tiennent la ligne ET les ouvriers (la cible
        la plus proche l'emporte), si bien que la marée vient s'écraser sur le front... ou sur un gisement exposé."""
        t0 = time.perf_counter()
        src = _base_sources(self.bx, self.by, (self.cols, self.rows))
        hold = sold[self.reg_state[self.reg[sold]] != REG_ROUT]
        if len(hold):
            cx = np.clip((self.x[hold] // CELL).astype(np.int64), 0, self.cols - 1)
            cy = np.clip((self.y[hold] // CELL).astype(np.int64), 0, self.rows - 1)
            src[cx, cy] = True
        if len(work):
            src[(self.x[work] // CELL).astype(np.int64), (self.y[work] // CELL).astype(np.int64)] = True
        _, self.fdx, self.fdy = _flow_field(self.cost, src)
        self.flow_ms = (time.perf_counter() - t0) * 1000.0

    # ------------------------------------------------------------------ économie : or, recrutement
    def _share_gold(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        """L'or d'un monstre tué est partagé entre les commandants dont les soldats le frappaient à ce pas :
        chaque attaquant reçoit or / nombre d'attaquants, au profit de son commandant. L'XP (étape H3) suit EXACTEMENT
        le même partage (le héros est un attaquant comme un autre) et va au héros du commandant, même mort."""
        if not len(atk):
            return
        tgt = s_target[atk]
        k = dead[tgt] & (self.team[tgt] == 1)
        a2, t2 = atk[k], tgt[k]
        if not len(a2):
            return
        n, prize = np.bincount(t2, minlength=CAP), self.champions.prize
        share = GOLD_BY_KIND[self.kind[t2]] * self.loot[t2] * prize[t2] / n[t2]
        owners = self.reg_owner[self.reg[a2]]
        share = share * (self._gold_mult() * self.aug.bounty())[owners]
        np.add.at(self.gold, owners, share)
        np.add.at(self.gold_earned, owners, share)
        xp = np.zeros(OWNERS)
        np.add.at(xp, owners, XP_BY_KIND[self.kind[t2]] * prize[t2] / n[t2])
        np.add.at(self.reg_xp, self.reg[a2], XP_BY_KIND[self.kind[t2]] * prize[t2] / n[t2] * self.aug.xp_mult()[owners])
        self.reg_xp[self.reg_hero] = 0.0                     # (un héros a la sienne : hero.py)
        for owner in np.flatnonzero(xp > 0):                  # 4 commandants au plus
            self.grant_xp(int(owner), float(xp[owner]))

    def _spell_kills(self, spelled: np.ndarray, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        """Monstres tués par un sort et frappés par AUCUN soldat à ce pas (sinon _share_gold les a déjà comptés) :
        leur or et leur XP vont au commandant qui a lancé le sort."""
        struck = np.zeros(CAP, dtype=bool)
        struck[s_target[atk]] = True
        k = spelled[dead[spelled] & (self.team[spelled] == 1) & ~struck[spelled]]
        self._credit(k, self.spell_by[k])

    def _credit(self, k: np.ndarray, owners: np.ndarray) -> None:
        """Or et XP de ces monstres tués, chacun en entier à son commandant de `owners`."""
        if not len(k):
            return
        gold = GOLD_BY_KIND[self.kind[k]] * self.loot[k] * self.champions.prize[k]
        gold = gold * (self._gold_mult() * self.aug.bounty())[owners]
        np.add.at(self.gold, owners, gold)
        np.add.at(self.gold_earned, owners, gold)
        xp = np.zeros(OWNERS)
        np.add.at(xp, owners, XP_BY_KIND[self.kind[k]] * self.champions.prize[k])
        for owner in np.flatnonzero(xp > 0):
            self.grant_xp(int(owner), float(xp[owner]))

    # ------------------------------------------------------------------ bâtiments (étape C1, content/buildings.py)
    def _add_building(self, btype: int, owner: int, x: float, y: float, hall: int = -1, done: bool = False) -> int:
        """Occupe une place de bâtiment (chantier neuf, ou bâtiment terminé si `done`) ; -1 si plus de place.
        `hall` : modèle d'une caserne, au niveau 1."""
        free = np.flatnonzero(self.b_type < 0)
        if not len(free):
            return -1
        b = int(free[0])
        d = BUILDINGS[btype]
        self.b_type[b], self.b_owner[b], self.b_hall[b] = btype, owner, hall
        self.b_tier[b], self.b_up[b] = int(hall >= 0), -1.0
        self.b_shot_t[b] = 0.0
        self.b_ang[b] = 0.0
        self.b_life[b] = np.inf
        self.b_version += 1
        self.b_x[b], self.b_y[b] = x, y
        self.b_prog[b] = 1.0 if done else 0.0
        self.b_hp[b] = d.hp if done else d.hp * BUILD_HP_START
        self.b_stall[b] = 0
        self.b_reg[b] = -1
        self.b_queue.pop(b, None)
        return b

    def _halls_for(self, owner: int, kind: int) -> np.ndarray:
        """Casernes terminées de ce commandant qui forment ce type (modèle ET niveau)."""
        hall, tier = HALL_OF.get(kind, (-2, 0))
        return np.flatnonzero((self.b_type == BARRACKS) & (self.b_owner == owner) & (self.b_hall == hall)
                              & (self.b_tier >= tier) & (self.b_prog >= 1.0))

    def barracks_of(self, owner: int, kind: int) -> int:
        """Une caserne terminée de ce commandant qui forme ce type ; -1 s'il n'en a pas (ou d'un niveau trop bas)."""
        b = self._halls_for(owner, kind)
        return int(b[0]) if len(b) else -1

    def can_upgrade(self, owner: int, b: int) -> str | None:
        """Raison pour laquelle cette caserne ne peut pas passer au niveau suivant (None = possible)."""
        if not (0 <= b < MAX_BUILDINGS and 0 <= owner < OWNERS) or self.b_type[b] != BARRACKS \
                or self.b_owner[b] != owner:
            return "ce n'est pas une de vos casernes"
        if self.b_prog[b] < 1.0:
            return "la caserne est encore en chantier"
        if self.b_up[b] >= 0:
            return "elle est déjà en cours"
        if self.b_tier[b] >= len(HALL_TIERS[int(self.b_hall[b])]):
            return "la caserne est déjà au niveau maximal"
        if self.gold[owner] < TIER_COST[int(self.b_tier[b])]:
            return "pas assez d'or"
        return None

    def upgrade(self, owner: int, b: int) -> bool:
        """Améliorer une caserne (payé d'un coup) : au bout de TIER_TIME s, le type du niveau suivant est débloqué. En
        attendant, elle ne commence plus de régiment ; celui qui sortait finit de sortir."""
        why = self.can_upgrade(owner, b)
        if why:
            if 0 <= owner < OWNERS:
                self.notify(owner, f"Amélioration impossible : {why}.")
            return False
        self.gold[owner] -= TIER_COST[int(self.b_tier[b])]
        self.b_up[b] = 0.0
        return True

    def cancel_upgrade(self, owner: int, b: int) -> bool:
        """Annuler l'amélioration en cours : remboursée en entier, l'avancement est perdu."""
        if not 0 <= b < MAX_BUILDINGS or self.b_owner[b] != owner or self.b_up[b] < 0 or self.b_type[b] != BARRACKS:
            return False
        self.gold[owner] += TIER_COST[int(self.b_tier[b])]
        self.b_up[b] = -1.0
        self.notify(owner, f"{HALLS[int(self.b_hall[b])].name} : amélioration annulée, or remboursé.")
        return True

    def _update_upgrades(self, dt: float) -> None:
        """Améliorations de casernes en cours (une poignée à la fois : boucle)."""
        for b in np.flatnonzero((self.b_up >= 0) & (self.b_type == BARRACKS)).tolist():
            self.b_up[b] += dt
            t = int(self.b_tier[b])
            if self.b_up[b] < TIER_TIME[t] - 1e-9:
                continue
            self.b_tier[b], self.b_up[b] = t + 1, -1.0
            h = int(self.b_hall[b])
            self.notify(int(self.b_owner[b]), f"{HALLS[h].name} : niveau T{t + 1}, "
                                              f"{UNITS[HALL_TIERS[h][t]].name.lower()} disponibles.")

    def can_build(self, owner: int, btype: int, x: float, y: float, hall: int = -1) -> str | None:
        """Raison pour laquelle ce commandant ne peut PAS bâtir ici (None = permis). Règles : content/buildings.py."""
        if not (0 <= owner < OWNERS and 0 <= btype < len(BUILDINGS)):
            return "bâtiment inconnu"
        d = BUILDINGS[btype]
        if d.life:
            return "seuls les ingénieurs nains la posent"
        if d.hall and hall not in FACTIONS[self.faction[owner]]["halls"]:
            return "caserne étrangère à votre faction"
        if d.base:
            return f"s'obtient en améliorant une {BUILDINGS[BUILDING_INDEX[d.base]].name.lower()}"
        same = np.isin(self.b_type, WALLS) & (self.b_life == np.inf) if d.wall else self.b_type == btype
        if d.limit and int((same & (self.b_owner == owner)).sum()) >= d.limit:
            return f"vous avez déjà {d.limit} bâtiments de ce type"
        if not (self.b_type < 0).any():
            return "plus de place pour un bâtiment"
        r = d.radius
        if not (r <= x <= self.w - r and r <= y <= self.h - r):
            return "hors de la carte"
        hq = math.hypot(x - self.bx, y - self.by)
        if hq < BASE_R + r + BUILD_GAP:
            return "trop près du château"
        mine = (self.b_owner == owner) & (self.b_type >= 0) & (self.b_prog >= 1.0)
        if hq > BUILD_R and not (np.hypot(self.b_x[mine] - x, self.b_y[mine] - y) <= BUILD_NEAR).any():
            return "trop loin du QG et de vos bâtiments"
        for a in np.linspace(0, 2 * math.pi, 8, endpoint=False):
            for k in (0.0, 1.0):
                px, py = x + math.cos(a) * r * k, y + math.sin(a) * r * k
                if self.blocked[int(px // CELL), int(py // CELL)]:
                    return "sur une falaise" if self.cliff[int(px // CELL), int(py // CELL)] else "sur un obstacle"
                if not d.wall and self.ramp[int(px // CELL), int(py // CELL)]:
                    return "sur une rampe"
        if len(self.dep) and (np.hypot(self.dep[:, 0] - x, self.dep[:, 1] - y) < DEP_R + r + BUILD_GAP).any():
            return "sur un gisement"
        used = self.b_type >= 0
        rad = np.array([BUILDINGS[t].radius for t in self.b_type[used]])
        gap = np.hypot(self.b_x[used] - x, self.b_y[used] - y)
        # Emplacement par défaut d'une caserne (anneau autour du QG, serré par construction) : seulement s'il est libre
        spot = d.hall and any(math.hypot(bx - x, by - y) < 1.0 for bx, by, _, _ in self.barracks)
        # deux tronçons de palissade (ou une palissade contre un bâtiment) se touchent : pas d'écart exigé
        wall = np.array([BUILDINGS[t].wall for t in self.b_type[used]], dtype=bool) | d.wall
        need = np.where(wall, rad + r - 1.0, rad + r + BUILD_GAP)
        if (gap < (1.0 if spot else need)).any():
            return "sur un autre bâtiment"
        for o in range(0 if spot else OWNERS):               # (l'anneau par défaut longe la place d'armes)
            for k in range(ROSTER_MAX):
                mx, my, _ = _muster(o, k, self.map)
                if math.hypot(mx - x, my - y) < MUSTER_CLEAR + r:
                    return "sur une place d'armes"
        return None

    def _ai_can_build(self, owner: int, btype: int, x: float, y: float, hall: int = -1) -> bool:
        """can_build pour une IA : jamais sur un chemin de la horde (un joueur, lui, en a le droit)."""
        if self.can_build(owner, btype, x, y, hall):
            return False
        for pts, width in self.map.paths:
            for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:], strict=True):
                vx, vy = bx - ax, by - ay
                t = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy + 1e-9)))
                if math.hypot(x - ax - t * vx, y - ay - t * vy) < width / 2 + BUILDINGS[btype].radius:
                    return False
        return True

    def construct(self, owner: int, btype: int, x: float, y: float, hall: int = -1, workers: list[int] = (),
                  queue: bool = False) -> bool:
        """Des ouvriers posent un chantier et vont le bâtir (payé au fil de la construction) ; `queue` : après les
        chantiers qu'ils ont déjà. La raison d'un refus est envoyée au joueur."""
        crew = self.workers_of(owner, workers)
        why = self.can_build(owner, btype, x, y, hall) if len(crew) else "il faut un ouvrier"
        if why:
            if 0 <= owner < OWNERS:
                self.notify(owner, f"Construction impossible : {why}.")
            return False
        b = self._add_building(btype, owner, x, y, hall if BUILDINGS[btype].hall else -1)
        self._give_jobs(crew, [b], queue)
        return b >= 0

    def construct_wall(self, owner: int, btype: int, ax: float, ay: float, bx: float, by: float,
                       workers: list[int] = (), queue: bool = False) -> int:
        """Tracé d'une palissade de A à B : tronçons jointifs de 2 x radius px (au moins un, au plus WALL_MAX_SEGS),
        posés un par un (chaque tronçon est vérifié par can_build ; ceux qui ne passent pas sont sautés : il reste une
        ouverture). Les ouvriers `workers` se partagent les tronçons. Renvoie le nombre de tronçons posés ; le joueur
        est prévenu des refus."""
        if not (0 <= btype < len(BUILDINGS)) or not BUILDINGS[btype].wall:
            return 1 if self.construct(owner, btype, ax, ay, -1, workers, queue) else 0
        crew = self.workers_of(owner, workers)
        if not len(crew):
            if 0 <= owner < OWNERS:
                self.notify(owner, "Construction impossible : il faut un ouvrier.")
            return 0
        d = BUILDINGS[btype]
        length = math.hypot(bx - ax, by - ay)
        n = max(1, min(WALL_MAX_SEGS, int(length // (2 * d.radius))))
        ux, uy = ((bx - ax) / length, (by - ay) / length) if length > 1e-6 else (1.0, 0.0)
        ang = math.atan2(uy, ux)
        new, why = [], None
        for i in range(n):
            x, y = ax + ux * d.radius * (2 * i + 1), ay + uy * d.radius * (2 * i + 1)
            w = self.can_build(owner, btype, x, y)
            if w:
                why = why or w
                continue
            b = self._add_building(btype, owner, x, y)
            if b >= 0:
                self.b_ang[b] = ang
                new.append(b)
        if new:                                                  # tout refusé : personne ne quitte son travail
            self._give_jobs(crew, new, queue)
        if why and 0 <= owner < OWNERS:
            self.notify(owner, f"{n - len(new)} tronçon(s) sur {n} impossible(s) : {why}.")
        return len(new)

    def _update_buildings(self, dt: float) -> None:
        """Chantiers : ils n'avancent que si des ouvriers y travaillent, de dt / build_time x build_rate(nombre
        d'ouvriers), et coûtent `cost` x cela à leur commandant ; sans ouvrier (pause) ou sans assez d'or, l'avancement
        est gardé. Les PV montent avec l'avancement. (Au plus quelques chantiers à la fois : boucle.) Les barricades
        s'usent et s'effondrent."""
        self.b_life -= dt
        for b in np.flatnonzero((self.b_type >= 0) & (self.b_life <= 0)):
            self._free_building(int(b))
        sites = np.flatnonzero((self.b_type >= 0) & (self.b_prog < 1.0))
        if not len(sites):
            return
        crew = np.bincount(self.w_job[self.alive & (self.team == 2) & (self.w_task == wk.BUILDING)],
                           minlength=MAX_BUILDINGS)
        self.b_stall[sites] = 2
        for b in sites[crew[sites] > 0]:
            d = BUILDINGS[int(self.b_type[b])]
            o = int(self.b_owner[b])
            step = min(dt / d.build_time * wk.build_rate(int(crew[b])) * self.aug.build_speed(o),
                       1.0 - float(self.b_prog[b]))
            price = self.building_cost(int(self.b_type[b])) * step
            self.b_stall[b] = int(self.gold[o] < price)
            if self.b_stall[b]:
                continue
            self.gold[o] -= price
            self.b_prog[b] = 1.0 if self.b_prog[b] + step >= 1.0 - 1e-9 else self.b_prog[b] + step
            if self.b_prog[b] >= 1.0:
                self.b_version += 1                          # terminé : une palissade se met à bloquer
            self.b_hp[b] = min(d.hp, self.b_hp[b] + d.hp * (1.0 - BUILD_HP_START) * step)

    def _final_bosses(self, units: np.ndarray) -> np.ndarray:
        """Parmi ces monstres, les boss de la dernière vague (ou d'une vague continuée) : finie à leur mort."""
        return units[np.isin(self.kind[units], self.boss_waves.get(self.wave, ()))]

    def _final_boss_alive(self) -> bool:
        return (0 < self.s.waves <= self.wave
                and len(self._final_bosses(np.flatnonzero(self._foes()))) > 0)

    def _besiege(self, bosses: np.ndarray, dt: float) -> None:
        """Boss final arrivé au château : il reste au pied des murs et frappe le QG jusqu'à sa mort."""
        for b in bosses.tolist():
            dx, dy = float(self.x[b]) - self.bx, float(self.y[b]) - self.by
            d = math.hypot(dx, dy) or 1.0
            self.x[b], self.y[b] = self.bx + dx / d * BASE_R, self.by + dy / d * BASE_R
            self.anim[b] = ANIM_ATTACK
            if b not in self.boss_hold and self.ice_t[b] <= 0:
                self.base_hp = max(0.0, self.base_hp - float(BASE_DMG[self.kind[b]]) * FINAL_SIEGE * dt)

    def _boss_side(self, b: int, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
        """Armure du boss `b` contre des attaquants placés en (xs, ys) : face, flancs, dos."""
        return boss_armour(BOSS_BODIES[int(self.kind[b])], float(self.face[b]), xs - self.x[b], ys - self.y[b])

    def _boss_front(self, bodies: np.ndarray, mons: np.ndarray, m_target: np.ndarray, prey: np.ndarray) -> None:
        """Un boss à face et dos s'en prend, parmi ses proies à portée, à celle qui l'oblige le moins à se tourner :
        tenu de face par une ligne, il ne se retourne pas contre ceux qui le contournent."""
        for b in bodies.tolist():
            dx, dy = self.x[prey] - self.x[b], self.y[prey] - self.y[b]
            near = np.flatnonzero(np.hypot(dx, dy) <= self.ks[self.kind[b], REACH])
            if len(near):
                off = np.abs((np.arctan2(dy[near], dx[near]) - self.face[b] + math.pi) % (2 * math.pi) - math.pi)
                m_target[mons == b] = prey[near[np.argmin(off)]]

    def _boss_turn(self, bodies: np.ndarray, before: np.ndarray, sold: np.ndarray, dt: float) -> None:
        """Il se tourne lentement (`before` = son orientation au pas dernier), et pas du tout quand il est coincé.
        Loin de tout soldat, il presse le pas."""
        for b, old in zip(bodies.tolist(), before.tolist(), strict=True):
            if b in self.boss_hold:
                self.vx[b] = self.vy[b] = 0.0
                self.face[b], self.anim[b] = old, ANIM_ROUT if self.u_air[b] else ANIM_IDLE
                continue
            body = BOSS_BODIES[int(self.kind[b])]
            most = body.turn * dt
            if body.march == 0:                             # planté dans son trou
                self.vx[b] = self.vy[b] = 0.0
                spit = self.worms.heading(b)
                if spit is not None or self.anim[b] == ANIM_WALK:      # vers son jet ; sans proie, il ne se tourne pas
                    self.face[b] = old if spit is None else spit
                    self.anim[b] = ANIM_IDLE if self.anim[b] == ANIM_WALK else self.anim[b]
            elif not (np.hypot(self.x[sold] - self.x[b], self.y[sold] - self.y[b]) < BOSS_MARCH_R).any():
                self.vx[b] *= body.march
                self.vy[b] *= body.march
            gap = (float(self.face[b]) - old + math.pi) % (2 * math.pi) - math.pi
            self.face[b] = old + min(most, max(-most, gap))

    def _boss_targets(self, b: int, atk, sold: np.ndarray, d: np.ndarray) -> list[tuple[float, float, int]]:
        """Points visés par l'attaque du boss `b` : (x, y, régiment). Plusieurs cercles : le centre d'autant de
        régiments différents, les plus proches d'abord ; coup d'un boss à face et dos : seulement devant lui."""
        ok = d <= atk.reach
        if atk.count > 1:
            out = []
            for i in np.flatnonzero(ok)[np.argsort(d[ok])].tolist():
                r = int(self.reg[sold[i]])
                if all(r != q for _, _, q in out):
                    mine = sold[self.reg[sold] == r]
                    out.append((float(self.x[mine].mean()), float(self.y[mine].mean()), r))
                    if len(out) == atk.count:
                        break
            return out
        if atk.stuck and int(self.kind[b]) in BOSS_BODIES:
            off = np.arctan2(self.y[sold] - self.y[b], self.x[sold] - self.x[b]) - self.face[b]
            ok &= np.abs((off + math.pi) % (2 * math.pi) - math.pi) <= math.pi / 3
        if not ok.any():
            return []
        i = int(np.argmin(np.where(ok, d, np.inf)))
        return [(float(self.x[sold[i]]), float(self.y[sold[i]]), int(self.reg[sold[i]]))]

    def fighting(self) -> bool:
        """Partie en cours : les boss attaquent (y compris un survivant pendant la pause)."""
        return self.phase in (PHASE_WAVE, PHASE_PAUSE)

    def _update_bosses(self, dt: float) -> None:
        """Attaques de zone des boss (content/bossattacks.py) : un boss vivant dont un soldat est à portée annonce sa
        prochaine attaque (message `aoe` : le client trace la forme qui se remplit), figée à l'annonce ; `warn` secondes
        plus tard elle blesse chaque soldat dedans (part de ses PV max, plus forte à chaque vague)."""
        bosses = np.flatnonzero(self.alive & (self.team == 1) & IS_BOSS[self.kind])
        live = set(bosses.tolist())
        if not self.fighting():
            bosses = bosses[:0]                    # partie finie : plus de nouvelle annonce (celles en cours tombent)
        self._boss_dashes(dt)
        for b in list(self.boss_hold):
            self.boss_hold[b] -= dt
            if self.boss_hold[b] <= 0 or b not in live:
                del self.boss_hold[b]
        for b in [k for k in self.boss_cd if k not in live]:
            self.boss_cd.pop(b, None)                        # (mort avant sa 1re attaque : absent de boss_n)
            self.boss_hold.pop(b, None)
            self.boss_n.pop(b, None)
        sold = None
        for b in bosses.tolist():
            attacks = BOSS_ROTATION.get(int(self.kind[b]))
            if not attacks:
                continue
            cd = self.boss_cd.get(b, BOSS_FIRST_DELAY) - dt
            if cd > 0:
                self.boss_cd[b] = cd
                continue
            if sold is None:
                sold = np.flatnonzero(self.alive & (self.team == 0) & ~self.u_air)     # hors d'atteinte = pas visé
            n = self.boss_n.get(b, 0)
            atk = attacks[n % len(attacks)]
            if not len(sold):
                self.boss_cd[b] = 0.0
                continue
            d = np.hypot(self.x[sold] - self.x[b], self.y[sold] - self.y[b])
            aims = self._boss_targets(b, atk, sold, d)
            if not aims:
                self.boss_cd[b] = 0.0                       # rien à portée : on réessaie au pas suivant
                continue
            self.boss_cd[b], self.boss_n[b] = atk.cooldown, n + 1
            if atk.stuck:
                self.boss_hold[b] = atk.warn + atk.stuck
                self.face[b] = math.atan2(aims[0][1] - self.y[b], aims[0][0] - self.x[b])
            self.announce_aoe(b, atk, aims)
        if not self.aoes:
            return
        for a in self.aoes:
            a["left"] -= dt
            r = a["reg"]
            if r >= 0 and self.reg_state[r] != REG_EMPTY and self.reg_owner[r] == a["owner"]:   # marque : elle suit
                dx, dy = float(self.reg_cx[r]) - a["x"], float(self.reg_cy[r]) - a["y"]
                d = math.hypot(dx, dy)
                step = min(d, a["chase"] * dt)
                if d > 1e-6:
                    a["x"] += dx / d * step
                    a["y"] += dy / d * step
        due = [a for a in self.aoes if a["left"] <= 0]
        self.aoes = [a for a in self.aoes if a["left"] > 0]
        if due:
            sold = np.flatnonzero(self.alive & (self.team == 0))
            for a in due:
                if a["dash"] and self.alive[a["boss"]] and self.team[a["boss"]] == 1:   # la ruée : il fonce
                    self.boss_dash[a["boss"]] = [math.cos(a["p"][0]), math.sin(a["p"][0]), a["p"][1]]
                hit = sold[bossattack_inside(a["shape"], a["p"], a["x"], a["y"], self.x[sold], self.y[sold])]
                if a["knock"]:
                    self.knock_units(a["x"], a["y"], hit, a["knock"])
                self.aoe_dmg[hit] += a["dmg"] * self.ks[self.kind[hit], HP] * self.forge.share(hit)
                self.aoe_hit = True

    def hold_taken(self, k, mult: float) -> None:
        """Pose « dégâts reçus x `mult` » sur le boss `k` (`unit`, `vuln`, `taken`), sans perdre la vulnérabilité qu'un
        sort lui a donnée (Dracula…)."""
        u = k.unit
        if self.vuln_t[u] <= 0:
            k.vuln = 1.0
        elif self.u_taken[u] != k.taken:                     # un sort vient de le rendre vulnérable
            k.vuln = float(self.u_taken[u])
        k.taken = mult * k.vuln
        self.u_taken[u] = k.taken

    def announce_aoe(self, b: int, atk, aims: list[tuple[float, float, int]],
                     start: tuple[float, float] | None = None) -> None:
        """Annonce l'attaque `atk` du boss `b` sur ces points (x, y, régiment) : `warn` s plus tard, elle tombe. Elle
        part du boss, ou de `start`."""
        ox, oy = start or (float(self.x[b]), float(self.y[b]))
        for tx, ty, r in aims:
            x, y, params = bossattack_aim(atk, ox, oy, tx, ty)
            self.aoe_id += 1
            reg = r if atk.chase > 0 else -1                # marque : le régiment du soldat le plus proche
            self.aoes.append({"id": self.aoe_id, "shape": atk.shape, "x": x, "y": y, "p": params, "left": atk.warn,
                              "boss": b, "dash": atk.dash, "dmg": bossattack_damage(atk.dmg, self.wave),
                              "reg": reg, "owner": int(self.reg_owner[reg]) if reg >= 0 else -1,
                              "chase": atk.chase, "knock": atk.knock})
            self.emit_fx({"t": "aoe", "id": self.aoe_id, "name": atk.name, "shape": atk.shape, "x": round(x),
                          "y": round(y), "p": [round(v, 3) for v in params], "dur": atk.warn, "mark": reg >= 0,
                          "u": b, "stuck": atk.stuck, "n": len(aims)})

    def _boss_dashes(self, dt: float) -> None:
        """Ruées en cours : le boss avance en ligne droite à BOSS_DASH_SPEED jusqu'au bout de la ligne annoncée, mais
        s'arrête devant un obstacle ou au bord de la carte."""
        for b in list(self.boss_dash):
            ux, uy, left = self.boss_dash[b]
            if not self.alive[b] or self.team[b] != 1:      # mort, ou sa place reprise par un vampire
                del self.boss_dash[b]
                continue
            step = min(left, BOSS_DASH_SPEED * dt)
            nx, ny = float(self.x[b]) + ux * step, float(self.y[b]) + uy * step
            cx, cy = int(nx // CELL), int(ny // CELL)
            if not (0 <= cx < self.cols and 0 <= cy < self.rows) or self.blocked[cx, cy]:
                del self.boss_dash[b]
                continue
            self.x[b], self.y[b] = nx, ny
            if left - step <= 0.5:
                del self.boss_dash[b]
            else:
                self.boss_dash[b][2] = left - step

    def building_cost(self, btype: int) -> float:
        d = BUILDINGS[btype]
        return d.cost * (self.aug.defence_cost() if d.wall or d.damage else 1.0)

    def _update_towers(self, mons: np.ndarray, dt: float) -> None:
        """Tours terminées (étape C2) : chacune tire toutes les `period` s sur le monstre vivant le plus proche à sa
        portée (volants compris). Le tir passe par spell_dmg / spell_by : appliqué avec les autres dégâts de ce pas, il
        rapporte or et XP au commandant de la tour s'il tue (_spell_kills). Tir visible : tireur TOWER_SHOT - place."""
        towers = np.flatnonzero((self.b_type >= 0) & (self.b_prog >= 1.0))
        if not len(towers):
            return
        reach = np.array([BUILDINGS[t].reach for t in self.b_type[towers]])
        towers, reach = towers[reach > 0], reach[reach > 0]
        if not len(towers):
            return
        period = np.array([BUILDINGS[t].period for t in self.b_type[towers]])
        self.b_shot_t[towers] = np.minimum(self.b_shot_t[towers] + dt, period)   # prête : tire dès qu'un monstre vient
        ready = self.b_shot_t[towers] >= period
        if not ready.any() or not len(mons):
            return
        towers, reach = towers[ready], reach[ready]
        up = self._on_high(self.b_x[towers], self.b_y[towers])
        reach = np.where(up, reach * HIGH_REACH, reach)
        tx, ty = self.b_x[towers], self.b_y[towers]
        far = float((np.hypot(tx - self.bx, ty - self.by) + reach).max())
        cand = mons[np.hypot(self.x[mons] - self.bx, self.y[mons] - self.by) <= far]
        if not len(cand):
            return
        d = np.hypot(self.x[cand][None, :] - tx[:, None], self.y[cand][None, :] - ty[:, None])   # tours x monstres
        best = np.argmin(d, axis=1)
        fire = d[np.arange(len(towers)), best] <= reach
        if not fire.any():
            return
        twin = self.aug.has("twin")[self.b_owner[towers]] & fire       # tours jumelles : le 2e plus proche aussi
        shots = [(towers[fire], cand[best[fire]], up[fire])]
        if twin.any() and len(cand) > 1:
            d2 = d[twin]
            d2[np.arange(len(d2)), best[twin]] = np.inf
            other = np.argmin(d2, axis=1)
            ok = d2[np.arange(len(d2)), other] <= reach[twin]
            shots.append((towers[twin][ok], cand[other[ok]], up[twin][ok]))
        towers, tgt, up = (np.concatenate(v) for v in zip(*shots, strict=True))
        self._anger(tgt[up], np.ones(int(up.sum()), dtype=bool))   # tour en hauteur : on vient la chercher
        dmg = np.array([BUILDINGS[t].damage for t in self.b_type[towers]]) * self.res_tower[self.b_owner[towers]]
        for i in np.flatnonzero(HAS_BODY[self.kind[tgt]]).tolist():
            dmg[i] *= self._boss_side(int(tgt[i]), self.b_x[towers[[i]]], self.b_y[towers[[i]]])[0]
        dmg *= self.champions.armor(tgt) * self.mobs.cover(tgt, self.b_x[towers], self.b_y[towers])
        if self.dark.any:
            dmg *= self.dark.cover(np.ones(len(tgt), dtype=bool), tgt, self.b_x[towers], self.b_y[towers])
        np.add.at(self.spell_dmg, tgt, dmg)
        self._tower_hits = (tgt, self.b_owner[towers], dmg)
        self.spell_by[tgt] = self.b_owner[towers]
        self.b_shot_t[towers] = 0.0
        self._shots.append(np.stack([TOWER_SHOT - towers, np.round(self.x[tgt]), np.round(self.y[tgt])], axis=1))

    def _high_posts(self, owner: int) -> list[tuple]:
        if not AI_HIGH or not self.has_high:
            return []
        f = FACTIONS[self.faction[owner]]
        return list(_plateau_posts(f["guard"], f["reserve"][0], self.map, float(self.ks[f["guard"], REACH]))[owner])

    def _ai_garrison(self, owner: int) -> None:
        """Vague suivante : la garnison perdue redevient à racheter (après les postes de la ligne)."""
        if not 0 <= self.high_lost[owner] < self.wave:
            return
        self.high_lost[owner] = -1
        mine = np.flatnonzero((self.reg_owner == owner) & (self.reg_state != REG_EMPTY)
                              & (self.reg_reserve == POST_HIGH))
        self.vacant[owner] += [p for p in self.high_posts[owner] if p not in self.vacant[owner] and (
            np.hypot(self.home_x[mine] - p[0], self.home_y[mine] - p[1]) > 1.0).all()]

    def _ai_tower(self, owner: int) -> bool:
        """IA riche : une tour devant son secteur, entre le QG et sa ligne (premier emplacement permis)."""
        _, _, face = hero_spawn(owner, self.map)
        for dist in (420.0, 520.0, 340.0, 620.0):
            for da in (0.0, 0.3, -0.3, 0.6, -0.6):
                x = self.bx + math.cos(face + da) * dist
                y = self.by + math.sin(face + da) * dist
                if self._ai_can_build(owner, TOWER, x, y):
                    return self._add_building(TOWER, owner, x, y) >= 0
        return False

    # --- Atelier et recherches (étape C4, content/research.py)
    def has_workshop(self, owner: int) -> bool:
        """Ce commandant a-t-il un atelier TERMINÉ (les recherches avancent) ?"""
        return bool(((self.b_type == WORKSHOP) & (self.b_owner == owner) & (self.b_prog >= 1.0)).any())

    def _research_tables(self) -> None:
        """Multiplicateurs de chaque commandant, refaits à partir des recherches finies : dégâts infligés et reçus
        par type d'unité (res_atk, res_taken : [commandant, type]), dégâts reçus par ses bâtiments, de ses tours,
        or des charges de ses ouvriers. Deux recherches du même effet se multiplient."""
        self.res_atk = np.ones((OWNERS, len(UNITS)))
        self.res_taken = np.ones((OWNERS, len(UNITS)))
        self.res_bld = np.ones(OWNERS)
        self.res_tower = np.ones(OWNERS)
        self.res_mine = np.ones(OWNERS)
        for o, i in zip(*np.nonzero(self.res_done), strict=True):
            r = RESEARCH[i]
            if r.stat in ("atk", "taken"):
                (self.res_atk if r.stat == "atk" else self.res_taken)[o, RES_GROUPS[r.group]] *= r.mult
            else:
                {"bld": self.res_bld, "tower": self.res_tower, "mine": self.res_mine}[r.stat][o] *= r.mult
        self.aug.tables()
        self.forge.tables()
        self._res_atk_on = bool((self.res_atk != 1.0).any())     # (rien à multiplier tant qu'aucune n'est faite)
        self._res_taken_on = bool((self.res_taken != 1.0).any())

    def can_research(self, owner: int, i: int) -> str | None:
        """Raison pour laquelle ce commandant ne peut PAS lancer la recherche `i` (None = permis)."""
        if not (0 <= owner < OWNERS and 0 <= i < len(RESEARCH)):
            return "recherche inconnue"
        if self.res_done[owner, i]:
            return "elle est déjà faite"
        if self.res_cur[owner] >= 0:
            return "une recherche est déjà en cours" if self.res_cur[owner] != i else "elle est déjà en cours"
        if REQUIRES[i] >= 0 and not self.res_done[owner, REQUIRES[i]]:
            return f"il faut d'abord « {RESEARCH[REQUIRES[i]].name} »"
        if not self.has_workshop(owner):
            return "il faut un atelier terminé"
        return None

    def research(self, owner: int, i: int) -> bool:
        """Lancer la recherche `i` (payée au fil de l'avancement), ou -1 = abandonner celle en cours (l'or déjà
        dépensé est perdu). La raison d'un refus est envoyée au joueur."""
        if i == -1 and 0 <= owner < OWNERS:
            if self.res_cur[owner] < 0:
                return False
            self.res_cur[owner], self.res_prog[owner], self.res_stall[owner] = -1, 0.0, 0
            return True
        why = self.can_research(owner, i)
        if why:
            if 0 <= owner < OWNERS:
                self.notify(owner, f"Recherche impossible : {why}.")
            return False
        self.res_cur[owner], self.res_prog[owner], self.res_stall[owner] = i, 0.0, 0
        return True

    def _update_research(self, dt: float) -> None:
        """Recherches en cours : comme un chantier, chacune avance de dt / time et coûte cost x cela ; sans or elle
        s'arrête, sans atelier terminé (détruit) elle attend ; l'avancement est gardé. (4 commandants au plus.)"""
        for o in np.flatnonzero(self.res_cur >= 0):
            i = int(self.res_cur[o])
            r = RESEARCH[i]
            if not self.has_workshop(int(o)):
                self.res_stall[o] = 2
                continue
            step = min(dt / r.time, 1.0 - float(self.res_prog[o]))
            price = r.cost * step
            if self.gold[o] < price:
                self.res_stall[o] = 1
                continue
            self.res_stall[o] = 0
            self.gold[o] -= price
            self.res_prog[o] += step
            if self.res_prog[o] >= 1.0 - 1e-9:
                self.res_done[o, i] = True
                self.res_cur[o], self.res_prog[o] = -1, 0.0
                self._research_tables()
                if int(o) in self.humans:
                    self.notify(int(o), f"Recherche terminée : {r.name}.")

    def research_state(self, owner: int) -> dict:
        """Recherches de ce commandant (dans `me`) : en cours (-1), avancement en %, arrêt (0 / 1 or / 2 atelier),
        faites (numéros), atelier terminé."""
        return {"cur": int(self.res_cur[owner]), "prog": int(100 * self.res_prog[owner]),
                "stall": int(self.res_stall[owner]), "done": [int(i) for i in np.flatnonzero(self.res_done[owner])],
                "shop": self.has_workshop(owner)}

    def _ai_workshop(self, owner: int) -> bool:
        """IA riche : un atelier DERRIÈRE le QG, à l'abri, du côté de son secteur (premier emplacement permis)."""
        _, _, face = hero_spawn(owner, self.map)
        for dist in (300.0, 380.0, 460.0, 560.0):
            for da in (0.5, -0.5, 0.9, -0.9, 0.0):
                x = self.bx + math.cos(face + math.pi + da) * dist
                y = self.by + math.sin(face + math.pi + da) * dist
                if self._ai_can_build(owner, WORKSHOP, x, y):
                    return self._add_building(WORKSHOP, owner, x, y) >= 0
        return False

    def _ai_research(self, owner: int) -> None:
        """IA : son atelier (assez riche), puis ses recherches dans l'ordre de research.AI_RESEARCH."""
        shop = (self.b_type == WORKSHOP) & (self.b_owner == owner)
        if not shop.any():
            if self.gold[owner] >= AI_WORKSHOP_AT:
                self._ai_workshop(owner)
            return
        if self.res_cur[owner] >= 0 or self.gold[owner] < AI_RESEARCH_AT:
            return
        for rid in AI_RESEARCH:
            if self.can_research(owner, RESEARCH_INDEX[rid]) is None:
                self.research(owner, RESEARCH_INDEX[rid])
                return

    def _building_targets(self, mons: np.ndarray, free: np.ndarray) -> np.ndarray:
        """Bâtiment frappé par chaque monstre libre (pas de soldat ni d'ouvrier à portée) : le plus proche à moins de
        son rayon + la portée du monstre ; -1 sinon. Grille de CELL px (un bâtiment par case : deux dans la même
        case, l'un des deux seulement est vu ; c'est sans conséquence), lue sur (2 BLD_GRID_RING + 1)² cases."""
        out = np.full(len(mons), -1, dtype=np.int64)
        if not len(mons) or not free.any() or not (self.b_type >= 0).any():
            return out
        if self.ramparts.any:                                # dans le passage d'une porte ouverte : on s'engouffre
            free = free & (self.ramparts.at(self.x[mons], self.y[mons]) != rmp.PASS)
        if self._bld_grid_v != self.b_version:
            self._bld_grid_v = self.b_version
            blds = np.flatnonzero((self.b_type >= 0) & ~self.ramparts.open)     # (une porte ouverte : on passe)
            self._bld_rad = np.zeros(MAX_BUILDINGS)
            self._bld_rad[blds] = [BUILDINGS[t].radius for t in self.b_type[blds]]
            pad = BLD_GRID_RING
            self._bld_rows = self.rows + 2 * pad
            self._bld_table = np.full((self.cols + 2 * pad) * self._bld_rows, -1, dtype=np.int64)
            cx = np.clip((self.b_x[blds] // CELL).astype(np.int64), 0, self.cols - 1) + pad
            cy = np.clip((self.b_y[blds] // CELL).astype(np.int64), 0, self.rows - 1) + pad
            self._bld_table[cx * self._bld_rows + cy] = blds
            far = np.hypot(self.b_x[blds] - self.bx, self.b_y[blds] - self.by) + self._bld_rad[blds]
            self._bld_far = float(far.max()) + 200.0
        mx, my = self.x[mons], self.y[mons]
        cand = np.flatnonzero(free & (np.hypot(mx - self.bx, my - self.by) < self._bld_far))
        if not len(cand):
            return out
        px, py = mx[cand], my[cand]
        reach = self.ks[self.kind[mons[cand]], REACH]
        pad, rows = BLD_GRID_RING, self._bld_rows
        base = ((np.clip((px // CELL).astype(np.int64), 0, self.cols - 1) + pad) * rows
                + np.clip((py // CELL).astype(np.int64), 0, self.rows - 1) + pad)
        best = np.full(len(cand), -1, dtype=np.int64)
        best_d = np.full(len(cand), np.inf)
        for ox in range(-pad, pad + 1):
            for oy in range(-pad, pad + 1):
                b = self._bld_table[base + ox * rows + oy]
                ok = b >= 0
                if not ok.any():
                    continue
                bb = np.maximum(b, 0)
                dist = np.hypot(px - self.b_x[bb], py - self.b_y[bb]) - self._bld_rad[bb]
                ok &= (dist < reach) & (dist < best_d)
                best = np.where(ok, b, best)
                best_d = np.where(ok, dist, best_d)
        out[cand] = best
        return out

    def _update_walls(self) -> None:
        """Palissades TERMINÉES (et barricades) : mur pour les monstres au sol (disque de BLOCK_R par tronçon dans la
        grille d'occupation, comme un soldat qui tient la ligne) et cases chères pour la carte de flux (PALISADE_COST).
        Refait seulement quand un bâtiment change (b_version)."""
        if self._wall_v == self.b_version:
            return
        self._wall_v = self.b_version
        walls = np.flatnonzero(np.isin(self.b_type, WALLS) & (self.b_prog >= 1.0) & ~self.ramparts.open)
        self.wall_occ[:] = False
        self.ramparts.refresh()
        if self.ramparts.any:                                # muraille : la horde reste au pied de la face extérieure
            self.wall_occ[self.ramparts.grid == rmp.FACE] = True
        cost, chase = self.base_cost.copy(), self.base_cost.copy()
        if len(walls):
            base = _occ_index(self.b_x[walls], self.b_y[walls], self.orows)
            for off in self.disc_flat:
                self.wall_occ[base + off] = True
            # cases de flux touchées par un tronçon (centre et deux bouts)
            r = BUILDINGS[PALISADE].radius
            for k in (-1.0, 0.0, 1.0):
                cx = np.clip(((self.b_x[walls] + np.cos(self.b_ang[walls]) * r * k) // CELL).astype(np.int64),
                             0, self.cols - 1)
                cy = np.clip(((self.b_y[walls] + np.sin(self.b_ang[walls]) * r * k) // CELL).astype(np.int64),
                             0, self.rows - 1)
                cost[cx, cy] = np.where(cost[cx, cy] > 0, PALISADE_COST, 0)
                chase[cx, cy] = np.where(chase[cx, cy] > 0, CHASE_WALL, 0)
        self.cost, self.chase_cost = cost, chase

    def _hit_buildings(self, m_bld: np.ndarray, mons: np.ndarray, dt: float) -> None:
        """Dégâts des monstres sur les bâtiments ; un bâtiment à 0 PV est détruit (son commandant est prévenu)."""
        att = m_bld >= 0
        hit = (self.ks[self.kind[mons[att]], DPS] * self.u_atk[mons[att]] * self.slow[mons[att]] * dt
               * self.res_bld[self.b_owner[m_bld[att]]]           # maçonnerie (C4)
               * SIEGE[self.kind[mons[att]]])                     # démolisseurs (Colosse)
        self.b_hp -= np.bincount(m_bld[att], weights=hit, minlength=MAX_BUILDINGS)
        self._fell_buildings()

    def hit_building(self, b: int, dmg: float) -> None:
        """Un coup de `dmg` PV à ce bâtiment (baril de sapeur, carreau de baliste)."""
        if self.b_type[b] >= 0:
            self.b_hp[b] -= dmg * self.res_bld[self.b_owner[b]]
            self._fell_buildings()

    def _fell_buildings(self) -> None:
        """Bâtiments à 0 PV : détruits, leur commandant est prévenu."""
        self.ramparts.share()
        for b in np.flatnonzero((self.b_type >= 0) & (self.b_hp <= 0)):
            o, t, h = int(self.b_owner[b]), int(self.b_type[b]), int(self.b_hall[b])
            what = (f"Bâtiment détruit : {HALLS[h].name} (T{int(self.b_tier[b])})." if h >= 0 else
                    f"Votre {BUILDINGS[t].name.lower()} est détruit{'e' if BUILDINGS[t].fem else ''}.")
            back = self._empty_barracks(int(b))
            gate = t == GATE and self.ramparts.gate[b] == b      # (une porte : un seul message)
            self._free_building(int(b))
            if o not in self.humans or (BUILDINGS[t].wall and not gate):     # (un tronçon de mur : pas de message)
                continue
            self.notify(o, what + (f" Recrues et amélioration en cours remboursées : {back} or." if back else ""))

    def _refund_todo(self, r: int) -> int:
        """Recrues d'un régiment pas encore sorties de la caserne : rayées et remboursées (or rendu, arrondi). Des
        survivants, gratuits, retournent au dépôt."""
        k, n = int(self.reg_kind[r]), len(self.reg_todo[r])
        if self.reg_free[r]:
            np.add.at(self.depot, (int(self.reg_owner[r]), np.array(self.reg_todo[r], dtype=np.int64)), 1)
            self.reg_todo[r], self.reg_free[r] = [], False
            return 0
        self.reg_todo[r] = []
        gold = n * self.reg_cost[k] / self.reg_cap[r]
        self.gold[self.reg_owner[r]] += gold
        return round(gold)

    def _empty_barracks(self, b: int) -> int:
        """Caserne détruite : sa file, son amélioration en cours et les recrues pas encore sorties sont remboursées ;
        ceux qui sont dehors forment un régiment incomplet. Renvoie l'or rendu."""
        q = self.b_queue.pop(b, [])
        q_up = self.b_type[b] == BARRACKS and self.b_up[b] >= 0
        back = int(sum(self.reg_cost[k] for k in q) + (TIER_COST[int(self.b_tier[b])] if q_up else 0))
        self.gold[self.b_owner[b]] += back
        if self.b_reg[b] >= 0:
            back += self._refund_todo(int(self.b_reg[b]))
            self.b_reg[b] = -1
        return back

    def scrap(self, owner: int, b: int) -> bool:
        """Abandonner un chantier : il disparaît, SCRAP_REFUND de l'or déjà dépensé est rendu."""
        if not (0 <= b < MAX_BUILDINGS) or self.b_type[b] < 0 or self.b_owner[b] != owner or self.b_prog[b] >= 1.0:
            return False
        self.gold[owner] += self.building_cost(int(self.b_type[b])) * float(self.b_prog[b]) * wk.SCRAP_REFUND
        self._free_building(b)
        return True

    def _free_building(self, b: int) -> None:
        """La place du bâtiment est libérée ; plus aucun ouvrier ne la garde dans sa liste (elle resservira)."""
        self.ramparts.gone(b)
        self.b_type[b], self.b_owner[b], self.b_hall[b], self.b_hp[b] = -1, -1, -1, 0.0
        self.b_tier[b], self.b_up[b] = 0, -1.0
        self.b_version += 1
        self.w_job[self.w_job == b] = -1                         # (_update_workers lui donne la suite)
        for jobs in self.w_jobs.values():
            if b in jobs:
                jobs.remove(b)

    def buildings_state(self) -> dict:
        """Bâtiments, communs à tous (JSON, toutes les 0,5 s) : [place, type, commandant, x, y, PV %, avancement %,
        modèle de caserne (-1), chantier arrêté (0 non / 1 faute d'or / 2 en pause, sans ouvrier), orientation en
        degrés (palissade), niveau de la caserne (0 = autre bâtiment), amélioration en cours % (-1 = aucune)] ; tronçon
        de porte : + état et 1er tronçon (Ramparts.state)."""
        out = []
        for b in np.flatnonzero(self.b_type >= 0):
            d = BUILDINGS[int(self.b_type[b])]
            out.append([int(b), int(self.b_type[b]), int(self.b_owner[b]), round(float(self.b_x[b])),
                        round(float(self.b_y[b])), int(math.ceil(100 * max(0.0, self.b_hp[b]) / d.hp)),
                        int(100 * self.b_prog[b]), int(self.b_hall[b]), int(self.b_stall[b]),
                        round(math.degrees(float(self.b_ang[b]))), int(self.b_tier[b]),
                        int(100 * self.b_up[b] / (TIER_TIME[int(self.b_tier[b])] if d.hall else self.ramparts.time(b)))
                        if self.b_up[b] >= 0 else -1, *self.ramparts.state(b)])
        return {"t": "buildings", "b": out}

    def _ai_sort_sites(self, owner: int) -> None:
        """Un joueur s'en va : l'IA abandonne ses chantiers en trop (palissades, casernes en double ou d'un modèle
        dont elle ne se sert pas), sinon elle y mettrait tout son or avant de bâtir ce qui lui manque."""
        f = FACTIONS[self.faction[owner]]
        want = {HALL_OF[k][0] for k in (*f["start"], f["guard"])}
        own = (self.b_owner == owner) & (self.b_type >= 0)
        want -= set(self.b_hall[own & (self.b_type == BARRACKS) & (self.b_prog >= 1.0)].tolist())
        sites = np.flatnonzero(own & (self.b_prog < 1.0))
        for b in sites[np.argsort(-self.b_prog[sites], kind="stable")].tolist():      # (les plus avancés d'abord)
            h = int(self.b_hall[b])
            if BUILDINGS[int(self.b_type[b])].wall or (self.b_type[b] == BARRACKS and h not in want):
                self.scrap(owner, b)
            want.discard(h)

    def _ai_barracks(self, owner: int) -> None:
        """IA : ses casernes, UN chantier à la fois (l'or manque au début). D'abord celles des postes à pourvoir, puis,
        avec un peu d'avance, celles de son armée et de la garde du QG. Un type d'un niveau pas encore atteint : elle
        améliore la caserne, tout de suite si rien ne peut le remplacer, sinon quand elle a de la marge. Riche et
        débordée (deux postes pour une même caserne occupée), elle en ajoute une seconde."""
        own = (self.b_type == BARRACKS) & (self.b_owner == owner)
        if (own & (self.b_prog < 1.0)).any():
            return
        f, gold = FACTIONS[self.faction[owner]], self.gold[owner]
        posts = [self._roster_kind(owner, p[4]) for p in self.vacant[owner]]
        todo = {HALL_OF[k][0] for k in self._ai_todo(owner)}     # casernes dont un poste vide a besoin MAINTENANT
        want = posts + ([*f["start"], f["guard"]] if gold >= AI_BARRACKS_AT else [])
        for k in dict.fromkeys(want):
            h, tier = HALL_OF[k]
            have = np.flatnonzero(own & (self.b_hall == h))
            more = (len(have) == 1 and gold >= AI_RICH and sum(HALL_OF[p][0] == h for p in posts) >= 2
                    and self.b_reg[have[0]] >= 0)
            if not len(have) or more:
                if self._ai_place(owner, BARRACKS, h):
                    return
            elif self.b_tier[have].max() < tier and (self.b_up[have] < 0).all():
                b = int(have[np.argmax(self.b_tier[have])])
                urgent = k in posts and self._ai_kind(owner, k) < 0
                spare = 0.0 if urgent else AI_UPGRADE_SPARE
                free = not self.b_queue.get(b) and (urgent or h not in todo)
                if free and gold >= TIER_COST[int(self.b_tier[b])] + spare:
                    self.upgrade(owner, b)
                    return

    def _ai_coming(self, owner: int) -> list[int]:
        """Types des régiments déjà en route vers un poste vide d'une IA : en file, en sortie, survivants en rang."""
        mine = [b for b, q in self.b_queue.items() if q and self.b_owner[b] == owner]
        out = self.b_reg[(self.b_owner == owner) & (self.b_reg >= 0)]
        regs = [int(r) for r in out if self.reg_state[r] == REG_REFORM]
        if self.forming[owner] >= 0:
            regs.append(int(self.forming[owner]))
        return [int(k) for b in mine for k in self.b_queue[b]] + [int(self.reg_kind[r]) for r in regs]

    def _ai_todo(self, owner: int) -> list[int]:
        """À recruter maintenant : un type par poste vide que l'IA PEUT pourvoir, sauf ceux déjà servis par un régiment
        en route (de ce type, sinon de même catégorie, sinon n'importe lequel)."""
        kinds = [k for k in (self._ai_kind(owner, p[4], p) for p in self.vacant[owner]) if k >= 0]
        shoots = self.ks[:, REACH] >= 60
        for c in self._ai_coming(owner):
            if kinds:
                kinds.remove(min(kinds, key=lambda k: (k != c, shoots[k] != shoots[c])))
        return kinds

    def _ai_kind(self, owner: int, kind: int, post: tuple | None = None) -> int:
        """Ce que l'IA peut recruter MAINTENANT pour un poste de ce type : lui, sinon le meilleur type débloqué de la
        même catégorie (mêlée ou tir) ; -1 si rien ne convient. `post` : sa faction peut préférer un autre type de
        cette catégorie à cet endroit (liens du Royaume)."""
        k = self._roster_kind(owner, kind)
        if self.barracks_of(owner, k) >= 0:
            rule = self.rules.get(self.faction[owner]) if post else None
            if rule is None:
                return k
            shoots = self.ks[:, REACH] >= 60
            return rule.ai_kind(owner, post, k, [x for x in FACTIONS[self.faction[owner]]["roster"]
                                                 if shoots[x] == shoots[k] and self.barracks_of(owner, x) >= 0])
        ranged = self.ks[k, REACH] >= 60
        ok = [x for x in FACTIONS[self.faction[owner]]["roster"]
              if (self.ks[x, REACH] >= 60) == ranged and x not in SUPPORT_KINDS and self.barracks_of(owner, x) >= 0]
        return max(ok, key=lambda x: self.reg_cost[x]) if ok else -1

    def _ai_place(self, owner: int, btype: int, hall: int) -> bool:
        """Chantier d'une caserne IA : son emplacement par défaut, sinon un autre de son secteur, sinon plus loin."""
        halls = FACTIONS[self.faction[owner]]["halls"]
        slots = [halls.index(hall) if hall in halls else 0, *range(HALL_SPOTS)]
        spots = [self.barracks[owner * HALL_SPOTS + i][:2] for i in slots]
        _, _, face = hero_spawn(owner, self.map)
        spots += [(self.bx + math.cos(face + da) * d, self.by + math.sin(face + da) * d)
                  for d in (380.0, 560.0, 680.0) for da in (0.45, -0.45, 0.7, -0.7)]
        # tout est pris (carte aux chemins larges) : partout autour du QG, en s'écartant peu à peu de son secteur
        spots += [(self.bx + math.cos(face + s * da) * d, self.by + math.sin(face + s * da) * d)
                  for da in np.arange(0.0, math.pi, 0.2) for s in (1, -1) for d in range(300, 881, 58)]
        for x, y in spots:
            if self._ai_can_build(owner, btype, x, y, hall):
                return self._add_building(btype, owner, x, y, hall) >= 0
        return False

    # ------------------------------------------------------------------ ouvriers (content/workers.py)
    def _ore_loads(self) -> tuple[np.ndarray, np.ndarray]:
        """Par gisement : distance à pied jusqu'au bord du QG et or d'une charge. La charge est telle que ORE_TEAM
        ouvriers rapportent l'or/s inscrit sur la carte, aller et retour compris."""
        if not len(self.dep):
            return np.zeros(0), np.zeros(0)
        i = np.minimum(self.dep[:, 0] // CELL, self.cols - 1).astype(np.int64)     # (gisement posé pile au bord)
        j = np.minimum(self.dep[:, 1] // CELL, self.rows - 1).astype(np.int64)
        cells = self.qg_dist[i, j].astype(np.float64)                 # (Dijkstra : 2 par case)
        walk = np.where(cells < 1e8, np.maximum(0.0, cells / 2 * CELL + 2.5 * CELL - BASE_R - ORE_RING), np.inf)
        speed = self.ks[WORKER_KINDS[0], SPEED]
        load = self.dep[:, 2] * (wk.MINE_TIME + 2 * walk / speed) / wk.ORE_TEAM
        return walk, np.where(np.isfinite(load), load, 0.0)

    def workers_of(self, owner: int, ids=None) -> np.ndarray:
        """Ouvriers vivants de ce commandant (parmi `ids` s'il est donné : numéros reçus d'un client, non fiables)."""
        mine = np.flatnonzero(self.alive & (self.team == 2) & (self.w_owner == owner))
        return mine if ids is None else mine[np.isin(mine, np.asarray(list(ids), dtype=np.int64))]

    def _home_deposit(self, owner: int) -> int:
        """Gisement où envoyer un ouvrier par défaut : parmi ceux de la base (les plus proches du QG), le plus près du
        secteur de ce commandant, en évitant ceux qui ont déjà beaucoup d'ouvriers. -1 s'il n'y en a aucun."""
        ok = np.flatnonzero(self.dep_load > 0)
        if not len(ok):
            return -1
        ok = ok[self.dep_dist[ok] <= self.dep_dist[ok].min() + wk.HOME_RING]
        at = self.w_dep[self.alive & (self.team == 2)]
        busy = np.bincount(at[at >= 0], minlength=len(self.dep))[ok]
        hx, hy, _ = hero_spawn(owner, self.map)
        return int(ok[np.argmin(np.hypot(self.dep[ok, 0] - hx, self.dep[ok, 1] - hy) + 60.0 * busy)])

    def _new_worker(self, owner: int) -> int:
        """Un ouvrier sort du QG, du côté de son gisement, et part récolter. -1 si plus de place d'unité."""
        d = self._home_deposit(owner)
        hx, hy, a = hero_spawn(owner, self.map)
        if d >= 0:
            a = math.atan2(self.dep[d, 1] - self.by, self.dep[d, 0] - self.bx)
        a += self.rng.uniform(-0.25, 0.25)
        r = BASE_R + 8.0 + self.rng.uniform(0.0, 40.0)
        kind = FACTIONS[self.faction[owner]]["worker"]
        u = self._spawn(2, kind, self.bx + r * math.cos(a), self.by + r * math.sin(a))
        if u < 0:
            return -1
        self.w_owner[u], self.w_dep[u], self.w_job[u] = owner, -1, -1
        self.w_cargo[u] = self.w_t[u] = 0.0
        self.w_task[u] = wk.IDLE
        self.w_path.pop(u, None)
        self.w_jobs.pop(u, None)
        self.face[u] = a
        if d >= 0:
            self._mine(u, d)
        return u

    def _worker_lost(self, u: int) -> None:
        """Ouvrier tué : sa charge est perdue, ses chantiers restent en pause."""
        self.w_owner[u] = -1
        self.w_dep[u] = self.w_job[u] = -1
        self.w_path.pop(u, None)
        self.w_jobs.pop(u, None)
        self.w_then.pop(u, None)

    def _go(self, u: int, task: int, gx: float, gy: float, near: float) -> bool:
        """L'ouvrier part vers (gx, gy) pour la tâche `task` ; il est arrivé à `near` px. False (il s'arrête) si aucun
        chemin n'y mène."""
        path = self._find_walk(float(self.x[u]), float(self.y[u]), gx, gy) if self.ramparts.any else None
        if path is None:                                         # (pas de porte ouverte : une échelle)
            path = self._find_path(float(self.x[u]), float(self.y[u]), gx, gy)
        self.w_wait[u], self.w_best[u], self.w_t[u] = 0.0, np.inf, 0.0
        if path is None:
            self.w_task[u] = wk.IDLE
            return False
        path = path + [(gx, gy)]
        self.w_task[u] = task
        self.w_gx[u], self.w_gy[u], self.w_ar[u] = gx, gy, near
        self.w_nx[u], self.w_ny[u] = path.pop(0)
        self.w_path[u] = path
        return True

    def _mine(self, u: int, d: int) -> bool:
        """L'ouvrier récolte au gisement `d` jusqu'à nouvel ordre (s'il porte déjà de l'or, il le rapporte d'abord)."""
        self.w_dep[u] = d
        self.w_job[u] = -1
        if self.w_cargo[u] > 0:
            return self._go(u, wk.CARRY, self.bx, self.by, BASE_R)
        # angle d'or : chacun sa place autour du filon ; bouchée par un rocher, il en essaie d'autres
        return any(self._go(u, wk.TO_ORE, float(self.dep[d, 0]) + ORE_RING * math.cos(a),
                            float(self.dep[d, 1]) + ORE_RING * math.sin(a), 6.0)
                   for a in u * 2.4 + np.arange(0.0, 6.0, 1.05))

    def _give_jobs(self, crew: np.ndarray, sites: list[int], queue: bool = False) -> None:
        """Ces ouvriers bâtiront ces chantiers ; `queue` : après ceux qu'ils ont déjà."""
        for u in crew.tolist():
            old = self.w_jobs.get(u, []) if queue else []
            if not queue:
                self.w_then.pop(u, None)
            self.w_jobs[u] = old + [b for b in sites if b not in old]
            if not old or self.w_job[u] < 0:
                self._next_job(u)

    def _next_job(self, u: int) -> None:
        """L'ouvrier prend un chantier de sa liste (où il y a le moins de monde, puis le plus proche) ; plus rien à
        bâtir : il retourne à son gisement, sinon il est libre."""
        o = int(self.w_owner[u])
        self.w_job[u] = -1
        jobs = [b for b in self.w_jobs.get(u, [])
                if self.b_type[b] >= 0 and self.b_owner[b] == o and self.b_prog[b] < 1.0]
        if jobs:
            at = self.w_job[self.alive & (self.team == 2)]
            busy = np.bincount(at[at >= 0], minlength=MAX_BUILDINGS)
            ranks = sorted(jobs, key=lambda b: (int(busy[b]),
                                                math.hypot(self.b_x[b] - self.x[u], self.b_y[b] - self.y[u])))
            for b in ranks:
                bx, by = float(self.b_x[b]), float(self.b_y[b])
                r = BUILDINGS[int(self.b_type[b])].radius + 12.0
                a = math.atan2(self.y[u] - by, self.x[u] - bx) + 0.5 * (u % 5 - 2)       # autour, sans s'empiler
                # (une place contre un rocher peut être bouchée : on vise alors le chantier lui-même)
                if (self._go(u, wk.TO_SITE, bx + r * math.cos(a), by + r * math.sin(a), 6.0)
                        or self._go(u, wk.TO_SITE, bx, by, r)):
                    self.w_job[u] = b
                    self.w_jobs[u] = jobs
                    return
        self.w_jobs.pop(u, None)
        then = self.w_then.pop(u, None)
        if then:
            self.w_dep[u] = -1
            self._go(u, wk.MOVE, *then, 4.0)
        elif self.w_dep[u] >= 0:
            self._mine(u, int(self.w_dep[u]))
        else:
            self.w_task[u] = wk.IDLE

    def _wall_run(self, b: int) -> list[int]:
        """Chantiers à reprendre avec le chantier `b` : pour une palissade, tous les tronçons en chantier qui le
        touchent de proche en proche (un tracé = un seul ouvrage) ; sinon lui seul."""
        d = BUILDINGS[int(self.b_type[b])]
        if not d.wall:
            return [b]
        left = np.flatnonzero((self.b_type == self.b_type[b]) & (self.b_owner == self.b_owner[b]) & (self.b_prog < 1.0))
        left = left[left != b]
        run, k = [b], 0
        while k < len(run) and len(left):
            near = np.hypot(self.b_x[left] - self.b_x[run[k]], self.b_y[left] - self.b_y[run[k]]) <= 3 * d.radius
            run += left[near].tolist()
            left = left[~near]
            k += 1
        return run

    def order_workers(self, owner: int, ids: list[int], do: str, target: int = -1, x: float = 0.0, y: float = 0.0,
                      queue: bool = False) -> int:
        """Ordre d'un joueur à ses ouvriers. `do` : "mine" (gisement `target`), "build" (aider au chantier `target` ou
        le reprendre), "move" (aller en x, y et y rester), "stop" (tout lâcher : un chantier est mis en PAUSE). Renvoie
        le nombre d'ouvriers qui obéissent."""
        crew = self.workers_of(owner, ids)
        if not len(crew):
            return 0
        if do == "build":
            if not (0 <= target < MAX_BUILDINGS and self.b_type[target] >= 0 and self.b_owner[target] == owner
                    and self.b_prog[target] < 1.0):
                return 0
            self._give_jobs(crew, self._wall_run(target), queue)
            return len(crew)
        if do == "mine" and not (0 <= target < len(self.dep) and self.dep_load[target] > 0):
            return 0
        if do not in ("mine", "move", "stop"):
            return 0
        if do == "move" and self.over_perch(x, y):                # rocher, ou terrain où l'on ne peut pas aller à pied
            x, y = self.nearest_ground(x, y)
        n = 0
        for i, u in enumerate(crew.tolist()):
            r, a = 13.0 * math.sqrt(i), i * 2.4                   # en tournesol autour du point : pas empilés
            gx = min(max(x + r * math.cos(a), 2.0), self.w - 2.0)
            gy = min(max(y + r * math.sin(a), 2.0), self.h - 2.0)
            if queue and do != "stop" and self.w_jobs.get(u):     # Maj : APRÈS ses chantiers
                if do == "mine":
                    self.w_dep[u] = target
                    self.w_then.pop(u, None)
                else:
                    self.w_then[u] = (gx, gy)
                n += 1
                continue
            self.w_jobs.pop(u, None)
            self.w_then.pop(u, None)
            if do != "stop" or self.w_job[u] < 0:                 # (chantier en pause : il garde son gisement)
                self.w_dep[u] = -1
            self.w_job[u] = -1
            if do == "mine":
                n += self._mine(u, target)
            elif do == "stop":
                self.w_task[u] = wk.IDLE
                n += 1
            else:
                n += self._go(u, wk.MOVE, gx, gy, 4.0) or self._go(u, wk.MOVE, x, y, 16.0)
        if n < len(crew):
            self.notify(owner, "Aucun chemin ne mène là-bas.")
        return n

    def train(self, owner: int, n: int = 1) -> bool:
        """Former un ouvrier au QG (payé tout de suite, un à la fois) ; n < 0 : annuler le dernier, remboursé."""
        if not 0 <= owner < OWNERS:
            return False
        if n < 0:
            if self.train_n[owner] <= 0:
                return False
            self.train_n[owner] -= 1
            self.gold[owner] += wk.WORKER_COST
            if not self.train_n[owner]:
                self.train_t[owner] = 0.0
            return True
        if (self.train_n[owner] >= wk.TRAIN_QUEUE or self.gold[owner] < wk.WORKER_COST
                or len(self.workers_of(owner)) + self.train_n[owner] >= wk.WORKERS_MAX):
            return False
        self.gold[owner] -= wk.WORKER_COST
        self.train_n[owner] += 1
        return True

    def _update_workers(self, dt: float) -> None:
        """Les ouvriers marchent, piochent, rapportent et bâtissent. Le déplacement est vectorisé ; seuls ceux qui
        CHANGENT de tâche à ce pas passent par une boucle Python (quelques-uns par seconde, 64 ouvriers au plus)."""
        for o in np.flatnonzero(self.train_n > 0):
            self.train_t[o] += dt
            if self.train_t[o] >= wk.WORKER_TIME and self._new_worker(int(o)) >= 0:
                self.train_n[o] -= 1
                self.train_t[o] = 0.0
        w = np.flatnonzero(self.alive & (self.team == 2))
        if not len(w):
            return
        task = self.w_task[w]
        # --- marche : droit vers le point de passage ; les ouvriers se faufilent (ni poussés, ni pousseurs)
        go = w[np.isin(task, wk.WALKING)]
        if len(go):
            x, y = self.x[go], self.y[go]
            dx, dy = self.w_nx[go] - x, self.w_ny[go] - y
            d = np.hypot(dx, dy) + 1e-9
            step = np.minimum(self.ks[self.kind[go], SPEED] * dt, d)
            nx, ny = np.clip(x + dx / d * step, 2, self.w - 2), np.clip(y + dy / d * step, 2, self.h - 2)

            def wall(px, py):
                return self.blocked[(px // CELL).astype(np.int64), (py // CELL).astype(np.int64)]
            stop = wall(nx, ny)                                  # coin de rocher : on glisse le long
            only_x = stop & ~wall(nx, y)
            only_y = stop & ~only_x & ~wall(x, ny)
            nx = np.where(stop & ~only_x, x, nx)
            ny = np.where(stop & ~only_y, y, ny)
            self.x[go], self.y[go] = nx, ny
            self.face[go] = np.arctan2(dy, dx)
            left = d - step
            close = left < self.w_best[go] - 0.5
            self.w_best[go] = np.where(close, left, self.w_best[go])
            self.w_wait[go] = np.where(close, 0.0, self.w_wait[go] + dt)
            there = np.hypot(self.w_gx[go] - nx, self.w_gy[go] - ny) <= self.w_ar[go] + 0.5
            for u in go[there]:
                self._arrived(int(u))
            for u in go[~there & (left <= 1.0)].tolist():        # point de passage atteint : le suivant
                path = self.w_path.get(u)
                if path:
                    self.w_nx[u], self.w_ny[u] = path.pop(0)
                    self.w_best[u], self.w_wait[u] = np.inf, 0.0
            for u in go[~there & (self.w_wait[go] >= W_STUCK)].tolist():
                self.w_tries[u] += 1
                gx, gy = float(self.w_gx[u]), float(self.w_gy[u])
                if self.w_tries[u] > 2:                          # tout près : ça ira ; sinon il renonce
                    self.w_tries[u] = 0
                    if math.hypot(gx - self.x[u], gy - self.y[u]) < self.w_ar[u] + 60.0:
                        self._arrived(u)
                    else:
                        self.w_task[u] = wk.IDLE
                elif not self._go(u, int(self.w_task[u]), gx, gy, float(self.w_ar[u])):
                    self.w_job[u] = -1
        # --- pioche : MINE_SLOTS à la fois par gisement, les autres attendent (le plus ancien d'abord)
        self.w_t[w] += dt
        task = self.w_task[w]
        for d in np.unique(self.w_dep[w[task == wk.WAIT_ORE]]):
            here = w[(self.w_dep[w] == d)]
            room = wk.MINE_SLOTS - int((self.w_task[here] == wk.MINING).sum())
            wait = here[self.w_task[here] == wk.WAIT_ORE]
            wait = wait[np.argsort(-self.w_t[wait], kind="stable")][:max(0, room)]
            self.w_task[wait], self.w_t[wait] = wk.MINING, 0.0
        for u in w[(self.w_task[w] == wk.MINING) & (self.w_t[w] >= wk.MINE_TIME)].tolist():
            self.w_cargo[u] = self.dep_load[self.w_dep[u]] * self.res_mine[self.w_owner[u]]       # prospection (C4)
            self._go(u, wk.CARRY, self.bx, self.by, BASE_R)
        # --- chantier fini, détruit ou abandonné : au suivant
        on = w[np.isin(self.w_task[w], (wk.TO_SITE, wk.BUILDING))]
        if len(on):
            b = np.maximum(self.w_job[on], 0)
            over = ((self.w_job[on] < 0) | (self.b_type[b] < 0) | (self.b_owner[b] != self.w_owner[on])
                    | (self.b_prog[b] >= 1.0))
            for u in on[over].tolist():
                self._next_job(u)
        # --- animation (4e = de l'or sur le dos : ANIM_ROUT ne sert pas aux ouvriers)
        task = self.w_task[w]
        walk = np.isin(task, wk.WALKING)
        self.anim[w] = np.where(np.isin(task, (wk.MINING, wk.BUILDING)), ANIM_ATTACK,
                                np.where(walk, np.where(self.w_cargo[w] > 0, ANIM_ROUT, ANIM_WALK), ANIM_IDLE))
        still = w[~walk & (task != wk.IDLE)]
        if len(still):
            site = self.w_task[still] == wk.BUILDING
            b, d = np.maximum(self.w_job[still], 0), np.maximum(self.w_dep[still], 0)
            dep = self.dep if len(self.dep) else np.zeros((1, 3))
            self.face[still] = np.arctan2(np.where(site, self.b_y[b], dep[d, 1]) - self.y[still],
                                          np.where(site, self.b_x[b], dep[d, 0]) - self.x[still])

    def _arrived(self, u: int) -> None:
        """L'ouvrier est arrivé au but de sa marche."""
        self.w_tries[u] = 0
        self.w_t[u] = 0.0
        task = int(self.w_task[u])
        if task == wk.CARRY:                                     # au QG : l'or est à son commandant
            o = int(self.w_owner[u])
            gold = float(self.w_cargo[u]) * float(self._gold_mult()[o])
            self.gold[o] += gold
            self.gold_earned[o] += gold
            self.ore_gold[o] += gold
            self.w_cargo[u] = 0.0
            self._next_job(u)
        else:
            self.w_task[u] = {wk.TO_ORE: wk.WAIT_ORE, wk.TO_SITE: wk.BUILDING}.get(task, wk.IDLE)

    def workers_state(self, owner: int) -> list[list[int]]:
        """Ouvriers de ce commandant (dans `me`) : [numéro d'unité, tâche, cible (gisement ou chantier, -1), or porté,
        chantiers restants]."""
        out = []
        for u in self.workers_of(owner).tolist():
            job = int(self.w_job[u])
            out.append([u, int(self.w_task[u]), job if job >= 0 else int(self.w_dep[u]), round(float(self.w_cargo[u])),
                        len(self.w_jobs.get(u, []))])
        return out

    def _ai_workers(self, owner: int) -> None:
        """IA : des ouvriers sur chaque chantier (2 au plus, jamais plus de la moitié de ses ouvriers), les autres à la
        récolte près du QG, et de nouveaux ouvriers tant qu'elle en a moins de AI_WORKERS."""
        mine = self.workers_of(owner)
        sites = np.flatnonzero((self.b_type >= 0) & (self.b_owner == owner) & (self.b_prog < 1.0))
        busy = [u for u in mine.tolist() if self.w_job[u] >= 0]
        for b in sites.tolist():
            here = int((self.w_job[mine] == b).sum())
            free = np.array([u for u in mine.tolist() if self.w_job[u] < 0], dtype=np.int64)
            want = min(2 - here, max(1, len(mine) // 2) - len(busy), len(free))
            if want <= 0:
                continue
            near = np.argsort(np.hypot(self.x[free] - self.b_x[b], self.y[free] - self.b_y[b]), kind="stable")
            self._give_jobs(free[near[:want]], [b])
            busy += free[near[:want]].tolist()
        for u in mine[self.w_task[mine] == wk.IDLE].tolist():
            d = self._home_deposit(owner)
            if d >= 0:
                self._mine(u, d)
        if (not self.train_n[owner] and (len(self.dep) or len(mine) < 2)      # (sans gisement : 2 bâtisseurs)
                and len(mine) < (AI_WORKERS_FIRST if self.vacant[owner] else AI_WORKERS)):
            self.train(owner)

    def reinforce(self, owner: int, regs: list[int]) -> int:
        """Compléter des régiments entamés : les soldats manquants (prix d'un régiment au prorata) sortent un par un
        de la caserne de leur type et rejoignent le régiment là où il est. Un mixte est complété avec son type
        majoritaire, une escouade avec les spécialistes qui lui manquent. Autant que l'or le permet, dans l'ordre
        donné ; renvoie le nombre de soldats commandés."""
        total = 0
        for r in dict.fromkeys(regs):
            if not (0 <= r < len(self.reg_state) and self.reg_owner[r] == owner and self.reg_state[r] == REG_LINE
                    and not self.reg_hero[r]):                # un héros ne se « complète » pas
                continue
            if self.reg_todo[r]:                              # des renforts sont déjà en route
                continue
            missing = self._missing(r)
            k = int(self.reg_kind[r])
            b = self._idle_barracks(owner, k)
            unit = self.reg_cost[k] / self.reg_cap[r]
            n = min(len(missing), int(self.gold[owner] // unit))
            if n <= 0 or b < 0:                               # pas de caserne de ce type, ou toutes occupées
                continue
            self.gold[owner] -= n * unit
            self.reg_door[r] = (float(self.b_x[b]), float(self.b_y[b]))
            self.reg_interval[r] = self.reg_timer[r] = REG_TIME * self.sortie(owner) / self.reg_cap[r]
            self.reg_todo[r], self.reg_free[r] = missing[:n], False
            self.b_reg[b] = r                                 # la caserne est occupée jusqu'au dernier renfort
            total += n
        return total

    def _refill_why(self, r: int) -> int:
        """Ce qui empêche de compléter ce régiment avec des survivants : 0 = rien, 1 = trop loin du château,
        2 = des ennemis sont trop proches."""
        cx, cy = self.reg_cx[r], self.reg_cy[r]
        if math.hypot(cx - self.bx, cy - self.by) > REFILL_R:
            return 1
        foe = self.alive & (self.team == 1)
        return 2 if (np.hypot(self.x[foe] - cx, self.y[foe] - cy) < ENGAGED_R).any() else 0

    def _refill_men(self, r: int, depot: np.ndarray) -> list[int]:
        """Survivants de ce dépôt qui ont leur place dans ce régiment (types, dans l'ordre des places)."""
        left, men = depot.copy(), []
        for k in self._missing(r):
            if left[k] > 0:
                left[k] -= 1
                men.append(k)
        return men

    def _refillable(self, owner: int) -> np.ndarray:
        return np.flatnonzero((self.reg_owner == owner) & (self.reg_state == REG_LINE) & ~self.reg_hero
                              & (self.reg_waver <= 0) & (self.reg_alive > 0) & (self.reg_alive < self.reg_cap))

    def refill(self, owner: int, regs: list[int]) -> int:
        """Compléter ces régiments avec les survivants du dépôt, gratuitement, dans l'ordre donné : près du château et
        loin des ennemis seulement. Ils en sortent un par un ; renvoie leur nombre."""
        total = 0
        can = set(self._refillable(owner).tolist()) if 0 <= owner < OWNERS else set()
        for r in dict.fromkeys(regs):
            if r not in can or self.reg_todo[r] or self._refill_why(r):
                continue
            men = self._refill_men(r, self.depot[owner])
            if not men:
                continue
            self.depot[owner] -= np.bincount(men, minlength=NK)
            dx, dy = self.reg_cx[r] - self.bx, self.reg_cy[r] - self.by
            d = math.hypot(dx, dy) + 1e-9
            self.reg_door[r] = (self.bx + (BASE_R + 10) * dx / d, self.by + (BASE_R + 10) * dy / d)
            self.reg_interval[r], self.reg_timer[r] = POOL_SPAWN, 0.0
            self.reg_todo[r], self.reg_free[r] = men, True
            total += len(men)
        return total

    def refill_state(self, owner: int) -> dict:
        """Régiments entamés que des survivants peuvent compléter : {régiment: [combien, empêchement (_refill_why ;
        3 = ils sont en train d'arriver), niveau du régiment une fois complété]}."""
        out = {}
        if not (self.depot[owner].any() or (self.reg_free & (self.reg_owner == owner)).any()):
            return out
        for r in self._refillable(owner).tolist():
            busy = bool(self.reg_todo[r])
            if busy and not self.reg_free[r]:                 # des renforts payés arrivent déjà
                continue
            n = len(self.reg_todo[r]) if busy else len(self._refill_men(r, self.depot[owner]))
            if n:
                here = int(self.reg_alive[r])
                after = int(vet.level(self.reg_xp[r] * here / (here + n)))
                out[r] = [n, 3 if busy else self._refill_why(r), after]
        return out

    def _missing(self, r: int) -> list[int]:
        """Types des soldats qui manquent à un régiment, dans l'ordre des places (escouade : ses spécialistes morts)."""
        k = int(self.reg_kind[r])
        if self.reg_mixed[r] or k not in SQUAD_MEN:
            return [k] * (int(self.reg_cap[r]) - int(self.reg_alive[r]))
        here = np.bincount(self.kind[self.alive & (self.team == 0) & (self.reg == r)], minlength=NK)
        out = []
        for man in men_of(k):
            if here[man] > 0:
                here[man] -= 1
            else:
                out.append(man)
        return out

    def _idle_barracks(self, owner: int, kind: int) -> int:
        """Caserne qui forme ce type, ne fait rien sortir, n'a rien en file ni d'amélioration en cours ; -1 sinon."""
        for b in self._halls_for(owner, kind).tolist():
            if self.b_reg[b] < 0 and self.b_up[b] < 0 and not self.b_queue.get(b):
                return b
        return -1

    def queued(self, owner: int) -> int:
        """Régiments payés qui attendent dans les files de toutes les casernes de ce commandant."""
        return sum(len(q) for b, q in self.b_queue.items() if self.b_owner[b] == owner)

    def _slot(self, owner: int, kind: int) -> int:
        """Emplacement de la place d'armes d'un type chez ce commandant (0 si sa faction ne l'a pas)."""
        roster = FACTIONS[self.faction[owner]]["roster"]
        return roster.index(kind) if kind in roster else 0

    def _roster_kind(self, owner: int, kind: int) -> int:
        """`kind` s'il est dans les casernes de la faction de ce commandant, sinon l'équivalent (même catégorie :
        mêlée ou tir), pour les postes de l'IA hérités d'une autre faction."""
        roster = FACTIONS[self.faction[owner]]["roster"]
        if kind in roster:
            return kind
        ranged = self.ks[kind, REACH] >= 60
        return next((k for k in roster if (self.ks[k, REACH] >= 60) == ranged), roster[0])

    def set_faction(self, owner: int, faction: str) -> bool:
        """Changer la faction d'un commandant (salon, ou avant la 1re vague sans salon) : la partie, pas encore
        commencée, est relancée pour que son armée de départ, ses casernes et les postes de son IA soient ceux de la
        nouvelle faction (mêmes joueurs, héros, carte)."""
        if not 0 <= owner < OWNERS or faction not in FACTIONS or not self.picks_open():
            return False
        if faction != self.faction[owner]:
            self.faction[owner] = faction
            self.s = replace(self.s, factions=tuple(self.faction))
            self.restart()
        return True

    def recruit(self, owner: int, kind: int, b: int = -1) -> bool:
        """Commander un régiment de `kind` (un type des casernes de sa faction) à la caserne `b`, ou, par défaut, à la
        moins chargée des casernes qui forment ce type : payé tout de suite, il sort dès qu'elle est libre. Refusé sans
        caserne du bon niveau, sans assez d'or, file de la caserne pleine ou plafond de régiments atteint."""
        if not (0 <= owner < OWNERS and 0 <= kind < NK and kind in FACTIONS[self.faction[owner]]["roster"]):
            return False
        ok = self._halls_for(owner, kind)
        if b >= 0:
            ok = ok[ok == b]
        if not len(ok):
            return False
        load = [len(self.b_queue.get(int(i), [])) + int(self.b_reg[i] >= 0) + int(self.b_up[i] >= 0) for i in ok]
        b = int(ok[int(np.argmin(load))])
        q = self.b_queue.setdefault(b, [])
        if (len(q) >= QUEUE_MAX or self._used_regs(owner) + self.queued(owner) >= self.max_regs(owner)
                or self.gold[owner] < self.reg_cost[kind]):
            return False
        self.gold[owner] -= self.reg_cost[kind]
        q.append(kind)
        return True

    def cancel_recruit(self, owner: int, b: int, i: int) -> bool:
        """Annuler le régiment n° `i` de la file de la caserne `b` (clic droit) : remboursé. Un régiment qui a commencé
        à sortir n'est plus dans la file : rien à annuler."""
        q = self.b_queue.get(b, [])
        if not (0 <= owner < OWNERS and 0 <= i < len(q)) or self.b_owner[b] != owner:
            return False
        self.gold[owner] += self.reg_cost[q.pop(i)]
        return True

    def _free_muster(self, owner: int, slot: int) -> tuple[float, float, float] | None:
        """Emplacement de sortie le plus proche de celui de `slot` où aucun régiment n'a son centre à < MUSTER_CLEAR :
        l'emplacement prévu d'abord, puis l'anneau de la place d'armes de part et d'autre, puis la couronne extérieure.
        Les points dans un obstacle sont écartés. None s'il n'y a plus de place du tout."""
        used = self.reg_state != REG_EMPTY
        cx, cy = self.reg_cx[used], self.reg_cy[used]
        mx, my, face = _muster(owner, slot, self.map)
        cands = [(mx, my)]
        r0 = math.hypot(mx - self.bx, my - self.by)
        a0 = math.atan2(my - self.by, mx - self.bx)
        for ring in (0.0, 90.0, -90.0, 180.0):
            for k in range(1, 16):
                for sgn in (1, -1):
                    a = a0 + sgn * k * MUSTER_CLEAR * 1.1 / max(r0 + ring, 1.0)
                    cands.append((self.bx + (r0 + ring) * math.cos(a), self.by + (r0 + ring) * math.sin(a)))
        for x, y in cands:
            if not (0 <= x < self.w and 0 <= y < self.h) or self.blocked[int(x // CELL), int(y // CELL)]:
                continue
            if not len(cx) or not (np.hypot(cx - x, cy - y) < MUSTER_CLEAR).any():
                return x, y, face
        return None

    def _update_recruits(self) -> None:
        """Chaque caserne libre (ni sortie ni amélioration en cours) prend le premier régiment de SA file et commence à
        le faire sortir : deux casernes font donc sortir deux régiments à la fois."""
        for b, q in list(self.b_queue.items()):
            if not q or self.b_reg[b] >= 0 or self.b_up[b] >= 0:
                continue
            owner, kind = int(self.b_owner[b]), q[0]
            spot = self._free_muster(owner, self._slot(owner, kind))
            if spot is None:                                 # plus aucune place : recrue remboursée, jamais bloquée
                q.pop(0)
                self.gold[owner] += self.reg_cost[kind]
                self.notify(owner, "Plus de place pour sortir la recrue : remboursée.")
                continue
            r = self._new_regiment(owner, kind, *spot)
            if r < 0:
                continue                                     # plus de place de régiment : on réessaie au pas suivant
            self.reg_files[r] = self.reg_tfiles[r] = MUSTER_FILES
            self.reg_todo[r] = list(men_of(kind))
            self.reg_interval[r] = self.reg_timer[r] = REG_TIME * self.sortie(owner) / KIND_SIZE[kind]
            self.reg_door[r] = (float(self.b_x[b]), float(self.b_y[b]))
            self.b_reg[b] = r
            q.pop(0)

    def _form_plan(self, owner: int, kind: int | None = None) -> tuple[int, list[int], int, bool] | None:
        """Régiment que ces survivants formeraient : (type, soldats dans l'ordre de sortie, effectif complet, mixte ?).
        `kind` : un type = régiment PUR (ou l'escouade de ce type), MIXED = les 40 plus nombreux, tous types ;
        None = au mieux (IA) : pur s'il n'y a qu'un type, mixte sinon. None s'il n'y a pas de quoi."""
        depot = self.depot[owner]
        present = np.flatnonzero(depot)
        if not len(present):
            return None
        squads = self._squads(owner)
        if squads:                                           # à escouades : jamais de mixte
            if kind is not None and kind not in squads:
                return None
            lead, men = max(((k, self._survivors(owner, k)) for k in ([kind] if kind is not None else squads)),
                            key=lambda s: len(s[1]))
            if not men or (owner not in self.humans and 2 * len(men) < KIND_SIZE[lead]):   # (IA : pas un moignon)
                return None
            return lead, men, int(KIND_SIZE[lead]), False
        if kind is None:
            kind = int(present[0]) if len(present) == 1 else MIXED
        if kind != MIXED:
            if not 0 <= kind < NK or not depot[kind]:
                return None
            return kind, [kind] * min(int(depot[kind]), int(KIND_SIZE[kind])), int(KIND_SIZE[kind]), False
        if len(present) < 2:
            return None
        take, room = np.zeros(NK, dtype=np.int64), REG_SIZE
        for k in np.argsort(-depot, kind="stable"):
            take[k] = min(room, int(depot[k]))
            room -= int(take[k])
        kinds = np.flatnonzero(take)
        men = [int(k) for k in sorted(kinds, key=lambda k: self.ks[k, REACH]) for _ in range(take[k])]
        return int(np.argmax(take)), men, REG_SIZE, len(kinds) > 1

    def form_state(self, owner: int) -> dict:
        """Choix de « Former un régiment » : `opts` = [[type (MIXED = mixte), effectif complet, {type: combien}, type
        dont le mixte garderait la compétence (-1)], …] ; `why` = 0, 1 (un régiment se forme déjà), 2 (place
        occupée)."""
        if not self.depot[owner].any() and self.forming[owner] < 0:
            return {"why": 0, "opts": []}
        opts = []
        for k in self._squads(owner) or [*np.flatnonzero(self.depot[owner]).tolist(), MIXED]:
            plan = self._form_plan(owner, k)
            if plan and (k != MIXED or plan[3]):
                n = np.bincount(plan[1], minlength=NK)
                core = plan[0] if plan[3] and self._dominates(n) else -1
                opts.append([k, plan[2], {int(m): int(n[m]) for m in np.flatnonzero(n)}, core])
        opts.sort(key=lambda o: (o[0] == MIXED, -sum(o[2].values())))
        return {"why": 1 if self.forming[owner] >= 0 else 2 if self._form_blocked(owner) else 0, "opts": opts}

    def _squads(self, owner: int) -> list[int]:
        return [k for k in FACTIONS[self.faction[owner]]["roster"] if k in SQUAD_MEN]

    @staticmethod
    def _dominates(n: np.ndarray) -> bool:
        return bool(n.max() >= MIXED_CORE * n.sum() - 1e-9)

    def _form_blocked(self, owner: int) -> bool:
        """La place où se forment les survivants est-elle occupée ?"""
        mx, my, _ = _muster(owner, 4, self.map)
        return bool(((self.reg_state != REG_EMPTY)
                     & (np.hypot(self.reg_cx - mx, self.reg_cy - my) < MUSTER_CLEAR)).any())

    def form(self, owner: int, kind: int | None = None) -> bool:
        """Former un régiment NEUF avec les survivants du dépôt, gratuitement (`kind` : voir _form_plan). Un MIXTE a un
        moral max de 70, le pas du plus lent, pivote moins vite ; mêlée devant, tireurs derrière."""
        if not 0 <= owner < OWNERS or self.forming[owner] >= 0:
            return False
        plan = self._form_plan(owner, kind)
        if plan is None or self._form_blocked(owner):
            return False
        lead, men, cap, mixed = plan
        ox, oy = self.map.out(self.map.angle((owner + 0.5) / OWNERS), 1.3)
        mx, my, face = _muster(owner, 4, self.map)
        r = self._new_regiment(owner, lead, mx, my, face)
        if r < 0:
            return False
        take = np.bincount(men, minlength=NK)
        self.depot[owner] -= take
        self.reg_todo[r], self.reg_free[r] = men, True
        self.reg_interval[r] = POOL_SPAWN
        self.reg_door[r] = (self.bx + (BASE_R + 10) * ox, self.by + (BASE_R + 10) * oy)
        self.reg_files[r] = self.reg_tfiles[r] = MUSTER_FILES
        self.reg_cap[r] = cap
        if mixed:
            self.reg_mixed[r] = True
            self.reg_core[r] = self._dominates(take)
            self.reg_gap[r] = SPACING
            self.reg_form[r] = LINE
            self.reg_max_morale[r] = self.reg_morale[r] = MIXED_MORALE
            self.reg_turn[r] = TURN_RATE * MIXED_TURN
            self.reg_speed[r] = self.ks[np.flatnonzero(take), SPEED].min()
        self.forming[owner] = r
        return True

    def _survivors(self, owner: int, lead: int) -> list[int]:
        """Soldats du dépôt qui peuvent tenir une place dans l'escouade de ce type, dans l'ordre des places."""
        left, out = self.depot[owner].copy(), []
        for man in men_of(lead):
            if left[man] > 0:
                left[man] -= 1
                out.append(man)
        return out

    def supply(self, owner: int, regs: list[int], auto: bool | None = None) -> int:
        """Armée moderne (content/factions/moderne.py) : envoyer ces escouades se ravitailler, ou, si `auto` est donné,
        régler leur départ automatique à sec. Renvoie le nombre d'escouades concernées."""
        return self.rules["moderne"].supply(owner, regs, auto)

    def order_ammo(self, owner: int) -> str | None:
        """Armée moderne : commander une livraison de caisses de munitions (raison du refus, None = commandée)."""
        return self.rules["moderne"].order(owner)

    def _on_ready(self, r: int) -> None:
        """Un régiment vient d'être formé. Celui d'un commandant IA va occuper un poste vacant (du même type si
        possible) ; sinon il garde sa place, qui devient son poste."""
        owner = int(self.reg_owner[r])
        self._set_home([r])
        if owner in self.humans or not self.vacant[owner]:
            return
        posts = self.vacant[owner]
        # la ligne d'abord, même type si possible
        shoots = self.ks[:, REACH] >= 60
        fit = [p for p in posts if p[5] != POST_HIGH or (                # plateau : tireurs au bord, mêlée à la rampe
            not self.reg_mixed[r] and shoots[self._roster_kind(owner, p[4])] == shoots[self.reg_kind[r]])]
        if fit:
            # (une mêlée ne prend un poste de tir, et l'inverse, que s'il n'y a rien d'autre)
            post = min(fit, key=lambda p: (not self.reg_mixed[r] and shoots[p[4]] != shoots[self.reg_kind[r]], p[5],
                                            self._roster_kind(owner, p[4]) != self.reg_kind[r]))
            posts.remove(post)
        else:                                                # rien pour lui : en réserve (il libère la place d'armes)
            post = _reserve_post(owner, 0, int(self.reg_kind[r]), self.map)
        self.reg_reserve[r] = post[5]
        self.reg_want[r] = post[4]                           # à sa mort, l'IA rachètera le type d'origine
        self._send(r, post[0], post[1], post[2], post[3])
        self._set_home([r])

    def player_state(self, owner: int) -> dict:
        """Ce que seul ce commandant voit (envoyé en JSON, hors snapshot commun)."""
        bar = np.flatnonzero((self.b_type == BARRACKS) & (self.b_owner == owner) & (self.b_prog >= 1.0))
        # Casernes terminées : [bâtiment, modèle, file (types), recrues pas encore sorties (-1 = rien en cours),
        # bloquée (plus de place pour sortir), type en train de sortir (-1)]
        shops = []
        for b in bar.tolist():
            r, q = int(self.b_reg[b]), self.b_queue.get(b, [])
            shops.append([b, int(self.b_hall[b]), list(q), len(self.reg_todo[r]) if r >= 0 else -1,
                          int(bool(q) and r < 0 and self.b_up[b] < 0), int(self.reg_kind[r]) if r >= 0 else -1])
        return {"t": "me", "gold": int(self.gold[owner]), "barracks": shops, "regs": self._used_regs(owner),
                "workers": self.workers_state(owner),
                "yield": round(float(self.res_mine[owner] * self._gold_mult()[owner]), 3),   # x prospection
                "train": [int(self.train_n[owner]), int(100 * self.train_t[owner] / wk.WORKER_TIME)],
                "depot": self.depot[owner].tolist(),
                "refill": self.refill_state(owner), "form": self.form_state(owner),
                "cores": {int(r): int(self.reg_kind[r]) for r in np.flatnonzero(
                    self.reg_core & (self.reg_owner == owner) & (self.reg_state != REG_EMPTY))},
                "forming": int(self.reg_pool[self.forming[owner]]) if self.forming[owner] >= 0 else -1,
                "hero": self.heroes[owner].private_state(), "abil": self._abilities_state(owner),
                "research": self.research_state(owner), "crates": self.rules["moderne"].stock(owner),
                "forge": self.forge.state(owner),
                "augs": {"offer": self.aug.offer[owner], "mods": self.aug.mods(owner)}}

    def _send(self, r: int, tx: float, ty: float, face: float, files: int) -> None:
        self.reg_tx[r], self.reg_ty[r] = self._off_cliff(tx, ty)
        self.reg_tface[r], self.reg_tfiles[r] = face, files
        self.reg_moving[r] = True
        self._plan_path(r)
        self._ordered(r)

    def _ai_abilities(self, mask: np.ndarray) -> None:
        """Compétences de troupe des régiments IA en ligne (`mask`) : la compétence propre (case 1) dès que des monstres
        sont à moins de AI_ABILITY_RANGE du centre du régiment (salve : à portée de tir ; barricade : à portée de pose,
        placée à mi-chemin). Celles qui dépensent l'enracinement attendent le 3e cran, ou le 1er si le moral baisse.
        Recharge et effet unique : voir use_ability."""
        regs = np.flatnonzero(mask & (self.reg_cd[:, 0] <= 0) & ~self.reg_loose)
        if not len(regs) or self.phase != PHASE_WAVE:
            return
        mons = np.flatnonzero(self.alive & (self.team == 1))
        if not len(mons):
            return
        mx, my = self.x[mons], self.y[mons]
        for r in regs:
            r = int(r)
            abilities = KIND_ABILITIES[int(self.reg_kind[r])]
            if not abilities:
                continue
            a = abilities[0]
            aim = self.rules[a.rule].ai_aim(r, a) if a.rule else None
            if aim is not None:
                if aim is not False:
                    self.use_ability(int(self.reg_owner[r]), [r], 0, *(aim if isinstance(aim, tuple) else ()))
                continue
            if a.spend and self.reg_cran[r] < (1 if self.reg_morale[r] < AI_ROOT_HURT else len(ROOT_AT)):
                continue
            reach = self.ks[self.reg_kind[r], REACH] if a.salvo else a.range or AI_ABILITY_RANGE
            near = np.hypot(mx - self.reg_cx[r], my - self.reg_cy[r]) < reach
            if np.count_nonzero(near) < AI_ABILITY_MIN:
                continue
            at = ()
            if a.range:
                gx, gy = float(mx[near].mean()), float(my[near].mean())
                at = (gx, gy) if a.radius else ((gx + float(self.reg_cx[r])) / 2, (gy + float(self.reg_cy[r])) / 2)
            self.use_ability(int(self.reg_owner[r]), [r], 0, *at)

    def _update_ai(self) -> None:
        """IA minimale des commandants sans joueur : tenir son poste et boucher les brèches.

        - Un régiment se débande (n'importe quel commandant) : la RÉSERVE IA de même catégorie (mêlée ou tir) la plus
          proche (< AI_RESERVE_RANGE) prend sa place ; à défaut, pour la mêlée, le régiment IA de mêlée immobile le
          plus proche (< AI_COVER_RANGE), ce qui ouvre un trou ailleurs.
        - Le régiment débandé disparaît (ses rescapés au dépôt) : celui qui le remplaçait garde ce poste ; le sien
          devient vacant (voir _free_regiment), et l'IA rachète de quoi l'occuper. Chaque IA commence avec des
          postes de réserve vacants (AI_RESERVE_N) : elle les achète dès qu'elle a l'or, après les postes de la ligne.
        - Plateau utile dans son secteur (_plateau_posts) : une GARNISON (tireurs au bord, mêlée en haut de la rampe) à
          la place de la réserve ; elle ne bouche pas les brèches et, perdue, n'est rachetée qu'à la vague suivante.
        - Un régiment IA qui n'a rien à faire et n'est pas à son poste y retourne (après une déroute par exemple)."""
        ai = np.array([o not in self.humans for o in self.reg_owner]) & ~self.reg_hero   # héros : _update_hero_ai
        melee = self.ks[self.reg_kind, REACH] < 60
        line = self.reg_state == REG_LINE
        for r in np.flatnonzero(ai & (self.reg_cover >= 0)):
            c = self.reg_cover[r]
            if not line[r] or self.reg_state[c] != REG_ROUT:
                self.reg_cover[r] = -1
                if line[r]:
                    self._send(int(r), self.home_x[r], self.home_y[r], self.home_face[r], int(self.home_files[r]))
        covered = set(self.reg_cover[self.reg_cover >= 0].tolist())
        idle = ai & line & ~self.reg_moving & (self.reg_cover < 0) & ~self.ai_lead & ~self.reg_away \
            & ~SUPPORT[self.reg_kind] & (self.support.to < 0)

        def nearest(mask, c, reach):
            cand = np.flatnonzero(mask)
            if not len(cand):
                return -1
            d = np.hypot(self.reg_cx[cand] - self.reg_tx[c], self.reg_cy[cand] - self.reg_ty[c])
            k = int(np.argmin(d))
            return int(cand[k]) if d[k] <= reach else -1

        for c in np.flatnonzero(self.reg_state == REG_ROUT):
            if int(c) in covered or self.reg_reserve[c] == POST_HIGH or SUPPORT[self.reg_kind[c]]:
                # une garnison perdue ne se remplace pas à chaud ; un soutien ne laisse pas de brèche
                continue
            same = idle & (melee == melee[c])
            # d'abord une réserve (mêlée ou tir), sinon un voisin de mêlée de la ligne
            r = nearest(same & (self.reg_reserve == POST_RESERVE), c, AI_RESERVE_RANGE)
            if r < 0 and melee[c]:
                r = nearest(same & (self.reg_reserve == POST_LINE), c, AI_COVER_RANGE)
            if r < 0:
                continue
            self.reg_cover[r] = c
            idle[r] = False
            self._send(r, self.reg_tx[c], self.reg_ty[c], self.reg_tface[c], int(self.reg_tfiles[c]))
        self._ai_abilities(ai & line)
        for rule in self.rules.values():
            rule.ai(ai & line)
        # Reformation puis achats : un commandant IA remplace ses régiments perdus (postes vacants)
        for owner in range(OWNERS):
            if owner in self.humans:
                continue
            # Survivants : dès AI_REFORM_AT pour un poste de la ligne ; un régiment complet seulement pour une réserve
            # (sinon les rescapés partent en réserve et il n'en reste plus assez pour la brèche qui va s'ouvrir)
            if self.endless:                                 # avant les renforts : sans elle, ils meurent pour rien
                self.forge.ai(owner, AI_RICH)
            self._ai_barracks(owner)
            self._ai_workers(owner)
            self._ai_garrison(owner)
            posts = self.vacant[owner]
            if posts:
                kind = self._roster_kind(owner, posts[0][4])
                full = int(KIND_SIZE[kind])
                need = math.ceil(AI_REFORM_AT * full / REG_SIZE) if any(p[5] == POST_LINE for p in posts) else full
            # (jamais pour un plateau : il lui faut des tireurs au bord, pas les survivants qui se présentent)
            if any(p[5] != POST_HIGH for p in posts) and self.depot[owner].sum() >= need:
                self.form(owner)
            for k in self._ai_todo(owner):
                if not self.recruit(owner, k):
                    break
            if self.vacant[owner] or self._ai_coming(owner):
                continue
            # Rien à remplacer : compléter les régiments les plus entamés, avec les survivants s'ils sont au château...
            if self.depot[owner].any():
                weak = self._refillable(owner)
                self.refill(owner, weak[np.argsort(self.reg_alive[weak], kind="stable")].tolist())
            mine = np.flatnonzero((self.reg_owner == owner) & line & ~self.reg_moving & ~self.reg_hero
                                  & ((self.reg_cap - self.reg_alive) * REG_SIZE >= AI_REINFORCE_AT * self.reg_cap))
            mine = [int(r) for r in mine[np.argsort(self.reg_alive[mine], kind="stable")] if not self.reg_todo[r]]
            if mine and self.reinforce(owner, mine):
                continue
            # ... puis, riche, la garde du QG (archers contre les volants qui passent les lignes)...
            used = self._used_regs(owner)
            guard = FACTIONS[self.faction[owner]]["guard"]
            if (self.guards[owner] < AI_GUARDS and self.barracks_of(owner, guard) >= 0 and used < self.max_regs(owner)
                    and self.gold[owner] >= AI_RICH + self.reg_cost[guard]):
                self.vacant[owner].insert(0, _guard_post(owner, int(self.guards[owner]), guard, self.map))
                self.guards[owner] += 1
                continue
            # ... puis, très riche, des tours devant son secteur (étape C2)
            towers = int(((self.b_type == TOWER) & (self.b_owner == owner)).sum())
            if towers < AI_TOWERS and self.gold[owner] >= AI_RICH + BUILDINGS[TOWER].cost:
                self._ai_tower(owner)
            # ... puis l'atelier et ses recherches (étape C4)
            self._ai_research(owner)
        # Retour au poste des régiments IA désœuvrés
        for r in np.flatnonzero(ai & line & ~self.reg_moving & ~self.ai_lead & ~self.reg_away & (self.reg_cover < 0)
                                & (self.support.to < 0) & (self.reg_kite_t > KITE_HOLD)):
            if math.hypot(self.reg_cx[r] - self.home_x[r], self.reg_cy[r] - self.home_y[r]) > 2.0:
                self._send(int(r), self.home_x[r], self.home_y[r], self.home_face[r], int(self.home_files[r]))
        self._update_hero_ai()

    def _plan_path(self, r: int) -> None:
        """Chemin du centre du régiment jusqu'à son objectif, autour des obstacles (tcod), réduit à quelques points
        de passage : on saute tous les points visibles en ligne droite. Vide = on y va tout droit."""
        self.reg_path[r] = []
        self.reg_best[r] = np.inf
        self.reg_wait[r] = 0.0
        self.reg_ghost[r] = False
        self.reg_side[r] = 0.0
        self.reg_shut[r] = self.reg_climb[r] = False
        if self.reg_fly[r]:                                  # héros volant : tout droit
            return
        sx, sy = float(self.reg_cx[r]), float(self.reg_cy[r])
        tx, ty = float(self.reg_tx[r]), float(self.reg_ty[r])
        if self.ramparts.any:
            path = self._find_walk(sx, sy, tx, ty)
            if path is not None:
                self.reg_path[r] = path
                return
            if self.ramparts.crossed(sx, sy, tx, ty) or self._find_path(sx, sy, tx, ty) is not None:
                o = int(self.reg_owner[r])                   # c'est bien un mur qui ferme la route
                self.reg_climb[r], self.reg_shut[r] = o not in self.humans, o in self.humans
                if self.reg_shut[r]:
                    self.notify(o, "Pas de passage : un mur ou une porte fermée barre la route. Le régiment attend.")
        self.reg_path[r] = self._find_path(sx, sy, tx, ty) or []

    def _find_walk(self, sx: float, sy: float, tx: float, ty: float) -> list[tuple[float, float]] | None:
        """_find_path quand il y a des murailles : par les portes ouvertes ou en faisant le tour ; on monte sur un mur,
        et on en descend, par l'intérieur."""
        ramp = self.ramparts
        clear = not ramp.crossed(sx, sy, tx, ty)
        a, z = ramp.off(sx, sy), ramp.off(tx, ty)
        for base, grid in ((self.march_cost, ramp.march), (self.plain_cost, ramp.walk)):
            if clear and _line_clear(base, sx, sy, tx, ty):
                return []
            path = self._find_path(*a, *z, (grid,))
            if path is not None:
                return [a] * (a != (sx, sy)) + path + [z] * (z != (tx, ty))
        return None

    def _find_path(self, sx: float, sy: float, tx: float, ty: float, grids=None) -> list[tuple[float, float]] | None:
        """Points de passage de (sx, sy) à (tx, ty) autour des obstacles (tcod), sans le but lui-même : large d'abord
        (loin des rochers), sinon au plus juste. [] = tout droit, None = aucun chemin."""
        for grid in grids or (self.march_cost, self.plain_cost):
            if _line_clear(grid, sx, sy, tx, ty):
                return []
            start = (min(max(int(sx // CELL), 0), self.cols - 1), min(max(int(sy // CELL), 0), self.rows - 1))
            goal = (min(max(int(tx // CELL), 0), self.cols - 1), min(max(int(ty // CELL), 0), self.rows - 1))
            if grid[start] == 0 or grid[goal] == 0:
                continue
            cells = tcod.path.path2d(grid, start_points=[start], end_points=[goal], cardinal=2, diagonal=3)
            if len(cells) < 2:
                continue
            pts = [((i + 0.5) * CELL, (j + 0.5) * CELL) for i, j in cells[1:-1]] + [(tx, ty)]
            path, cur = [], (sx, sy)
            k = 0
            while k < len(pts) - 1:
                far = k
                for m in range(len(pts) - 1, k, -1):              # le point le plus loin encore visible
                    if _line_clear(grid, cur[0], cur[1], pts[m][0], pts[m][1]):
                        far = m
                        break
                if far == len(pts) - 1:
                    break
                path.append(pts[far])
                cur = pts[far]
                k = far + (1 if far == k else 0)
            return path
        return None

    def _march(self, r: int, dt: float, boxes: dict) -> None:
        if self.reg_shut[r]:                                 # il attend qu'une porte s'ouvre (ramparts.refresh)
            return
        cx, cy = float(self.reg_cx[r]), float(self.reg_cy[r])
        tx, ty = float(self.reg_tx[r]), float(self.reg_ty[r])
        step = (float(self.reg_speed[r]) * float(self.reg_mul[r, 2]) * float(FORM_SPEED[self.reg_form[r]])
                * float(self.f_speed[r]) * MARCH_SPEED * dt)
        if self.reg_lag[r]:                                  # ses soldats passent la rampe : le bloc les attend
            step *= STRAGGLE_SLOW
        path = self.reg_path[r]
        while path and math.hypot(path[0][0] - cx, path[0][1] - cy) <= max(step, 8.0):
            path.pop(0)
            self.reg_best[r] = np.inf                        # nouveau but intermédiaire : on repart de zéro
        dist = math.hypot(tx - cx, ty - cy)
        if not path and dist <= max(step, 1e-6):
            self.reg_cx[r], self.reg_cy[r] = tx, ty
            self.reg_face[r] = self.reg_tface[r]
            self.reg_files[r] = self.reg_tfiles[r]
            self.reg_moving[r] = False
            self.reg_wait[r] = 0.0
            self.reg_ghost[r] = False
            if self.reg_queue[r]:                            # ordre suivant de la file (Maj + clic droit)
                nx, ny, nf, nfiles = self.reg_queue[r].pop(0)
                self._send(r, nx, ny, nf, nfiles)
            return
        gx, gy = path[0] if path else (tx, ty)
        # Progrès : si l'on ne se rapproche plus du but depuis STUCK_WAIT secondes (attente ou contournement qui
        # tourne en rond dans un passage trop étroit), on passe en force ; les soldats s'écartent entre eux.
        gd = math.hypot(gx - cx, gy - cy)
        if gd < self.reg_best[r] - 0.5:
            self.reg_best[r] = gd
            self.reg_wait[r] = 0.0
        else:
            self.reg_wait[r] += dt
            if self.reg_wait[r] >= STUCK_WAIT:
                self.reg_ghost[r] = True
        heading = math.atan2(gy - cy, gx - cx)
        face = float(self.reg_face[r])
        files, alive, form = int(self.reg_files[r]), int(self.reg_alive[r]), int(self.reg_form[r])
        gap = float(self.reg_gap[r])
        here = _obb(cx, cy, face, files, alive, form, gap)
        # Régiments qui gênent : tous les autres régiments solides, sauf ceux en marche de numéro plus grand (c'est
        # à eux de s'écarter : sinon deux régiments face à face s'attendraient l'un l'autre)
        # Un héros (un homme seul) passe entre les régiments : rien ne le gêne
        others = [] if self.reg_hero[r] else [b for o, b in boxes.items()
                                              if o != r and not (self.reg_moving[o] and o > r)]

        def hits(nb: tuple, b: tuple) -> bool:
            # Gêné si l'on recouvre b ; si on le recouvre DÉJÀ (bousculade), seul un mouvement qui réduit le
            # recouvrement est permis
            d = _obb_depth(nb, b)
            return d > 0 and d > _obb_depth(here, b) - 1e-6

        # Écarts de cap à essayer : tout droit, puis de plus en plus de côté, d'abord du côté opposé au centre du
        # régiment qui gêne (jusqu'au pas de côté pur, à 90°)
        # Le côté est choisi une fois et gardé tant qu'on est gêné (sinon le bloc hésite et oscille sur place)
        side = float(self.reg_side[r])
        if side == 0.0:
            side = 1.0
            sx0, sy0 = cx + math.cos(heading) * step, cy + math.sin(heading) * step
            ahead = _obb(sx0, sy0, face, files, alive, form, gap)
            for b in others:
                if hits(ahead, b):
                    cross = math.cos(heading) * (b[1] - cy) - math.sin(heading) * (b[0] - cx)
                    side = -1.0 if cross > 0 else 1.0
                    break
        offsets = [0.0] + [o * side for o in STEER] + [-o * side for o in STEER]
        moved = False
        if self.reg_ghost[r]:
            # En force : tout droit, jusqu'à ce que la voie soit de nouveau libre
            nx, ny = cx + math.cos(heading) * step, cy + math.sin(heading) * step
            if not any(hits(_obb(nx, ny, face, files, alive, form, gap), b) for b in others):
                self.reg_ghost[r] = False
                self.reg_wait[r] = 0.0
            offsets = []
            moved = True
        for off in offsets:
            h = heading + off
            nx, ny = cx + math.cos(h) * step, cy + math.sin(h) * step
            if off and (self.blocked[min(int(nx // CELL), self.cols - 1), min(int(ny // CELL), self.rows - 1)]
                        or (not self.reg_climb[r] and self.ramparts.crossed(cx, cy, nx, ny))):
                continue
            nb = _obb(nx, ny, face, files, alive, form, gap)
            if not any(hits(nb, b) for b in others):
                moved = True
                # tout droit : plus gêné, on oubliera le côté ; sinon on garde le côté qui a marché
                self.reg_side[r] = 0.0 if off == 0.0 else side
                break
        if not moved:
            return                                           # on attend que la voie se libère
        ci = (min(max(int(nx // CELL), 0), self.cols - 1), min(max(int(ny // CELL), 0), self.rows - 1))
        was = (min(int(cx // CELL), self.cols - 1), min(int(cy // CELL), self.rows - 1))
        if self.cliff[ci] and not self.cliff[was] and not self.reg_fly[r]:
            # Face à une falaise (coin de rampe, bloc dévié) : on GLISSE le long, et on recalcule le chemin une fois par
            # seconde sans oublier depuis quand on attend
            if self.tick % TICK_RATE == r % TICK_RATE:
                wait, ghost = float(self.reg_wait[r]), bool(self.reg_ghost[r])
                self._plan_path(r)
                self.reg_wait[r], self.reg_ghost[r] = wait, ghost
            tries = [(cx + math.copysign(step, gx - cx), cy), (cx, cy + math.copysign(step, gy - cy))]
            if abs(gy - cy) > abs(gx - cx):
                tries.reverse()
            for nx, ny in tries:
                if not self.blocked[min(max(int(nx // CELL), 0), self.cols - 1),
                                    min(max(int(ny // CELL), 0), self.rows - 1)]:
                    break
            else:
                return
        self.reg_cx[r], self.reg_cy[r] = nx, ny
        # Loin : on se tourne vers la marche ; près du but (< 3 rangs) : vers l'orientation demandée. Pas de pivot
        # qui ferait mordre le bloc sur un autre régiment.
        want = heading if (path or dist > 3 * SPACING) else float(self.reg_tface[r])
        diff = (want - face + math.pi) % (2 * math.pi) - math.pi
        turn = float(self.reg_turn[r]) * dt
        nf = face + max(-turn, min(turn, diff))
        here = _obb(nx, ny, face, files, alive, form, gap)
        if self.reg_ghost[r] or not any(hits(_obb(nx, ny, nf, files, alive, form, gap), b) for b in others):
            self.reg_face[r] = nf

    def _update_regiments(self, dt: float, sold: np.ndarray) -> None:
        n_reg = len(self.reg_state)
        self.reg_alive = np.bincount(self.reg[sold], minlength=n_reg) if len(sold) else np.zeros(n_reg, np.int64)
        # Héros tombés : leur régiment reste (en attente de la réapparition) ; héros vivants : moral toujours plein
        for r in np.flatnonzero(self.reg_hero & (self.reg_state == REG_LINE) & (self.reg_alive == 0)):
            self._hero_down(int(r))
        self.reg_morale[self.reg_hero] = 100.0
        line = self.reg_state == REG_LINE
        calm = np.hypot(self.reg_cx - self.bx, self.reg_cy - self.by) < HQ_CALM_R
        rate = MORALE_REGEN * np.where(calm, 2.0, 1.0)
        regen = np.minimum(self.reg_max_morale, self.reg_morale + rate * dt)
        self.reg_morale = np.where(line & (self.reg_waver <= 0), regen, self.reg_morale)
        # Moral à zéro : il chancelle, puis c'est la déroute
        zero = line & (self.reg_morale <= 0) & ~self.reg_hero & (self.reg_steady <= 0)    # (un héros : jamais)
        broke = self._update_waver(dt, line, zero) if WAVER_TIME > 0 else zero
        self.reg_state[broke] = REG_ROUT
        self._on_rout(np.flatnonzero(broke))
        self._update_charges(dt, sold)
        for r in np.flatnonzero(broke):                      # renforts pas encore sortis : remboursés
            self._refund_todo(int(r))
        # Plus personne sur le terrain (déroute terminée, ou anéanti) : le régiment disparaît ; ses rescapés sont au
        # dépôt de survivants de son commandant
        for r in np.flatnonzero((self.reg_alive == 0) & ((self.reg_state == REG_ROUT) | line) & ~self.reg_hero):
            self._free_regiment(int(r))
        self._update_recruits()
        # Rassemblement : les recrues (ou les survivants reformés, ou les renforts d'un régiment en ligne) sortent une
        # par une et prennent leur place
        filling = np.array([bool(t) for t in self.reg_todo]) & (self.reg_state == REG_LINE)
        for r in np.flatnonzero(((self.reg_state == REG_REFORM) & ~self.reg_hero) | filling):
            if filling[r] and self.reg_free[r] and self._refill_why(int(r)):
                self._refund_todo(int(r))                    # il s'éloigne, ou l'ennemi arrive : le reste rentre
                continue
            self.reg_timer[r] -= dt
            todo = self.reg_todo[r]
            while self.reg_timer[r] <= 0 and todo:
                ang = self.reg_face[r] + self.rng.uniform(-0.8, 0.8)
                i = self._spawn(0, todo[0], self.reg_door[r, 0] + math.cos(ang) * 12,
                                self.reg_door[r, 1] + math.sin(ang) * 12, reg=int(r), slot=int(self.reg_alive[r]))
                if i < 0:
                    break
                todo.pop(0)
                self.join_xp(r)
                self.reg_alive[r] += 1
                self.reg_timer[r] += self.reg_interval[r]
            self.reg_pool[r] = len(todo)
            if not todo and self.reg_state[r] == REG_REFORM:
                self.reg_state[r] = REG_LINE                 # au complet : il attend les ordres
                self.reg_morale[r] = self.reg_max_morale[r]
                self.forming[self.forming == r] = -1
                self._on_ready(int(r))
        for b in np.flatnonzero(self.b_reg >= 0):            # dernier soldat sorti : la caserne est libre
            if not self.reg_todo[self.b_reg[b]]:
                self.b_reg[b] = -1
        # Marche en bloc : le centre du 1er rang avance vers l'objectif (en suivant ses points de passage) au pas du
        # régiment, tourné dans le sens de la marche (au plus TURN_RATE rad/s) ; il contourne les autres régiments ;
        # à l'arrivée il prend l'orientation et la largeur demandées. (Au plus 24 régiments : boucle Python.)
        mv = np.flatnonzero((self.reg_state == REG_LINE) & self.reg_moving & ~self.reg_lock
                            & (self.reg_waver <= 0))         # chancelant : l'ordre attend
        if len(mv):
            solid = np.flatnonzero((self.reg_state != REG_ROUT) & (self.reg_alive > 0) & ~self.reg_hero)
            boxes = {int(o): _obb(self.reg_cx[o], self.reg_cy[o], self.reg_face[o], int(self.reg_files[o]),
                                  int(self.reg_alive[o]), int(self.reg_form[o]), float(self.reg_gap[o])) for o in solid}
            for r in mv:
                self._march(int(r), dt, boxes)
        # Les rangs se resserrent : les slots sont renumérotés 0..n-1 dans chaque régiment (comme Total War)
        if self.tick % 5 == 0:
            s = np.flatnonzero(self.alive & (self.team == 0))
            if len(s):
                ranged = self.ks[self.kind[s], REACH] >= 60      # mixtes : mêlée devant, tireurs derrière
                order = s[np.lexsort((self.slot[s], ranged, self.reg[s]))]
                r = self.reg[order]
                start = np.r_[0, np.flatnonzero(np.diff(r)) + 1]
                counts = np.diff(np.r_[start, len(order)])
                self.slot[order] = np.arange(len(order)) - np.repeat(start, counts)

    # ------------------------------------------------------------------ réseau
    def static_info(self) -> dict:
        return {"t": "hello", "w": self.w, "h": self.h, "base": [self.bx, self.by, BASE_R],
                "obstacles": [list(r) for r in self.map.obstacles], "map": self.map.info(), "maps": catalog(),
                "plateaus": [p.info() for p in self.map.plateaus],
                "talents": {h.id: [n.info() for n in h.talents] for h in HEROES.values()},
                "refill_r": REFILL_R, "augments": ag.info(), "relics": rl.info(),
                "night": {"speed": NIGHT_SPEED, "gold": NIGHT_GOLD},
                "hero_rest": {"r": HERO_REGEN_R, "part": HERO_REGEN},
                "relic_slots": rl.SLOTS, "champions": chp.catalog(), "levels": vet.info(),
                "waver": {"secs": WAVER_TIME, "hero_r": WAVER_HERO_R},
                "heroes": hero_sheets(), "troops": troop_sheets(self.ks),
                "tick_rate": TICK_RATE, "snap_every": SNAPSHOT_EVERY, "pos_scale": self.pos_scale, "cap": CAP,
                "owners": OWNERS, "reg_size": REG_SIZE, "reg_sizes": KIND_SIZE.tolist(),
                "abilities": [[{"id": a.id, "name": a.name, "desc": a.desc, "cooldown": a.cooldown,
                                "duration": a.duration, "spend": a.spend, "range": a.range, "wall": a.wall,
                                "radius": a.radius, "ammo": a.ammo, "line": a.line, "ally": a.ally}
                               for a in abs_] for abs_ in KIND_ABILITIES],
                "gauges": [g.info() for g in GAUGES],
                **{k: v for rule in self.rules.values() for k, v in rule.info().items()},
                "spreads": KIND_SPREAD.tolist(),
                "spacing": SPACING,
                "formations": {"names": list(FORM_NAMES), "labels": list(FORM_LABELS), "descs": list(FORM_DESCS),
                               "kinds": [list(f) for f in KIND_FORMS]},   # permises par type, défaut en tête
                "buildings": bld.info(), "research": research_info(), "forge": fg.info(),
                "build_r": BUILD_R, "build_near": BUILD_NEAR,
                "build_gap": BUILD_GAP,
                "musters": [[round(v) for v in _muster(o, k, self.map)[:2]] for o in range(OWNERS)
                            for k in range(ROSTER_MAX)],
                "costs": REG_COST.tolist(), "roster_max": ROSTER_MAX, "reg_time": REG_TIME,
                "worker": {"kinds": {f: d["worker"] for f, d in FACTIONS.items()}, "cost": wk.WORKER_COST,
                           "time": wk.WORKER_TIME, "max": wk.WORKERS_MAX, "queue": wk.TRAIN_QUEUE,
                           "team": wk.ORE_TEAM, "base": BASE_INCOME, "refund": wk.SCRAP_REFUND},
                "halls": [{"id": h.id, "name": h.name, "faction": h.faction, "desc": h.desc,
                           "tiers": list(HALL_TIERS[i])} for i, h in enumerate(HALLS)],
                "tiers": {"cost": list(TIER_COST), "time": list(TIER_TIME)},
                "factions": {f: list(d["roster"]) for f, d in FACTIONS.items()},
                "queue_max": QUEUE_MAX,
                "max_regs": {f: d.get("max_regs", MAX_REGS_PER_OWNER) for f, d in FACTIONS.items()},
                "deposits": [[round(x), round(y), g] for x, y, g in self.map.deposits],
                "loads": [round(float(v), 1) for v in self.dep_load], "dep_r": DEP_R, "bestiary": bestiary(self.ks),
                "params": {k: [v, *PARAM_LIMITS[k]] for k, v in self.params_values().items()},
                "paths": [{"points": [[round(x), round(y)] for x, y in pts], "width": wd}
                          for pts, wd in self.map.paths]}

    def _burst_blows(self, u: np.ndarray, s_target: np.ndarray, boost: np.ndarray, dt: float,
                     fire: np.ndarray | None = None) -> np.ndarray:
        """Dégâts de ce pas des tireurs par coups `u` (UnitDef.burst) : tout le coup au moment du tir, rien entre deux.
        Même horloge que les tirs visibles (_visible_shots, appelé juste après, la remet à zéro). Ralenti
        (`fire`, tir en marche) : il recharge moins vite, mais chaque balle garde sa force."""
        k, out = self.kind[u], np.zeros(len(u))
        if fire is not None:
            boost, dt = boost / np.maximum(fire[u], 1e-9), dt * fire[u]
        now = np.flatnonzero(self.shot_t[u] + dt >= SHOT_PERIOD[k] * (1 + 0.25 * self.wobble[u]))
        if len(now):
            power = self.ks[k[now], DPS] * SHOT_PERIOD[k[now]] * boost[now]
            for rule in self.rules.values():
                power = rule.burst(u[now], s_target[u[now]], power)
            out[now] = power
        return out

    def _reload(self, ranged: np.ndarray, s_target: np.ndarray, dt: float) -> None:
        """Un tireur par coups sans cible recharge quand même (moins vite en marche) et garde son arme prête : il tire
        dès qu'un monstre arrive. Chacun met son temps à épauler (0 à 0,8 s) : un feu roulant, pas une balle de trop."""
        u = ranged[BURST[self.kind[ranged]] & ~OWN_AIM[self.kind[ranged]]]
        u = u[s_target[u] < 0]
        if len(u):
            k = self.kind[u]
            ready = SHOT_PERIOD[k] * (1 + 0.25 * self.wobble[u]) - 0.8 * (np.abs(self.wobble[u]) * 7 % 1)
            slow = np.where(self.reg_moving[self.reg[u]], MARCH_FIRE[k], 1.0)
            self.shot_t[u] = np.maximum(self.shot_t[u], np.minimum(self.shot_t[u] + dt * slow, ready))

    def _visible_shots(self, atk: np.ndarray, s_target: np.ndarray, dt: float | np.ndarray) -> None:
        """Tirs visibles des archers et des mages qui ont une cible (voir SHOT_PERIOD). `dt` : tableau par
        unité quand des tireurs sont ralentis (_fire_factor)."""
        ra = atk[SHOT_PERIOD[self.kind[atk]] > 0]
        if not len(ra):
            return
        self.shot_t[ra] += dt[ra] if isinstance(dt, np.ndarray) else dt
        period = SHOT_PERIOD[self.kind[ra]] * (1 + 0.25 * self.wobble[ra])
        fire = ra[self.shot_t[ra] >= period]
        if len(fire):
            self.shot_t[fire] = 0.0
            tg = s_target[fire]
            self._shots.append(np.stack([fire, np.round(self.x[tg]), np.round(self.y[tg])], axis=1))
            for rule in self.rules.values():
                rule.shots(fire, tg)

    def _shot_block(self) -> bytes:
        """Bloc final du snapshot : nombre de tirs (u16) puis les tirs (SHOT_DTYPE) ; vide la liste."""
        rows = np.concatenate(self._shots)[-MAX_SHOTS:] if self._shots else np.zeros((0, 3))
        self._shots = []
        shots = np.empty(len(rows), dtype=SHOT_DTYPE)
        shots["id"] = rows[:, 0]
        shots["x"] = np.clip(rows[:, 1], 0, 65535)
        shots["y"] = np.clip(rows[:, 2], 0, 65535)
        return np.uint16(len(shots)).tobytes() + shots.tobytes()

    def _flags(self, idx: np.ndarray) -> np.ndarray:
        d8 = np.round(self.face[idx] / (math.pi / 4)).astype(np.int64) % 8
        owner = np.where(self.reg[idx] >= 0, self.reg_owner[np.maximum(self.reg[idx], 0)],
                         np.maximum(self.w_owner[idx], 0))         # ouvriers : pas de régiment, leur commandant
        owner = np.where(self.team[idx] == VAMPIRE, self.v_owner[idx], owner)
        return (d8 | (self.anim[idx].astype(np.int64) << 3) | (owner << 5)).astype(np.uint8)

    def _records(self, idx: np.ndarray, jump: np.ndarray | None = None) -> bytes:
        """Unités en 8 o. `jump` (masque sur toutes les unités) : celles-ci ne sont pas nouvelles, elles ont SAUTÉ
        (bond du héros) : bit 7 des flags (FLAG_JUMP), le client les déplace d'un coup sans les compter mortes."""
        units = np.empty(len(idx), dtype=SNAP_DTYPE)
        units["id"] = idx
        units["x"] = self.known_x[idx]
        units["y"] = self.known_y[idx]
        units["kind"] = self.kind[idx] | np.where(
            (self.team[idx] == VAMPIRE) | ((self.team[idx] == 1) & ~IS_MONSTER[self.kind[idx]]), KIND_VAMPIRE, 0)
        flags = self._flags(idx)
        if jump is not None:
            flags = np.where(jump[idx], flags | FLAG_JUMP, flags).astype(np.uint8)
        units["flags"] = flags
        return units.tobytes()

    def _head(self, typ: int, count: int) -> bytes:
        used = np.flatnonzero(self.reg_state != REG_EMPTY)
        n_reg = len(used)
        regs = np.empty(n_reg, dtype=REG_DTYPE)
        regs["id"] = used
        regs["state"] = (self.reg_state[used] | (self.reg_moving[used].astype(np.int64) << 2)
                         | (self.reg_form[used] << 3))           # bits 3-5 : formation (content/formations.py)
        regs["morale"] = np.clip(self.reg_morale[used], 0, 100).astype(np.uint8)
        regs["alive"] = np.minimum(self.reg_alive[used], 255)
        regs["pool"] = np.minimum(self.reg_pool[used], 255)
        regs["owner"] = self.reg_owner[used]
        regs["kind"] = np.where(self.reg_mixed[used], MIXED, self.reg_kind[used])
        turn = 256 / (2 * math.pi)
        regs["face"] = np.round(self.reg_face[used] * turn).astype(np.int64) % 256
        regs["tface"] = np.round(self.reg_tface[used] * turn).astype(np.int64) % 256
        regs["files"] = self.reg_files[used]
        regs["tfiles"] = self.reg_tfiles[used]
        regs["cx"] = np.clip(self.reg_cx[used], 0, 65535)
        regs["cy"] = np.clip(self.reg_cy[used], 0, 65535)
        regs["tx"] = np.clip(self.reg_tx[used], 0, 65535)
        regs["ty"] = np.clip(self.reg_ty[used], 0, 65535)
        head = np.zeros(1, dtype=HEADER)
        head["type"] = typ
        head["nreg"] = n_reg
        head["count"] = count
        head["tick"] = self.tick
        head["sim_ms"] = self.sim_ms
        head["leaks"] = self.leaks
        return head.tobytes() + regs.tobytes()

    def snapshot(self, want_key: bool = False) -> tuple[bytes, bytes | None]:
        """Renvoie (delta, keyframe). Le delta va à tous les clients déjà synchronisés ; la keyframe (si demandée)
        aux nouveaux venus. Les deux décrivent EXACTEMENT le même état (positions « connues » des clients).

        keyframe (type 1) : en-tête + régiments + toutes les unités (8 o : id, x, y, type, flags).
        delta    (type 2) : en-tête + régiments + masque des vivants (512 o) + unités NOUVELLES (8 o chacune,
                            `count` dans l'en-tête) + pour chaque autre vivant, par id croissant : dx, dy (int8, en
                            1/8 px) et flags. Le déplacement est borné à ±127 : le serveur retient ce que le client
                            connaît et rattrape l'écart au snapshot suivant (pas de dérive). Une unité qui a SAUTÉ
                            plus loin (bond du héros) est renvoyée en entier avec FLAG_JUMP (bit 7 des flags) : le
                            client la place d'un coup, sans la compter morte (sinon elle glisserait ~2 s).
        Puis, dans les deux : nombre de tirs visibles (u16) et les tirs (6 o : tireur, point visé en px) ; ils ne
        sont envoyés que dans le delta (la keyframe en annonce 0).
        """
        alive = self.alive
        new = alive & (~self.prev_alive | self.spawned)
        moved = alive & self.prev_alive & ~self.spawned
        tx = np.clip(np.round(self.x * self.pos_scale), 0, 65535).astype(np.int64)
        ty = np.clip(np.round(self.y * self.pos_scale), 0, 65535).astype(np.int64)
        jump = moved & ((np.abs(tx - self.known_x) > 127) | (np.abs(ty - self.known_y) > 127) | self.turned)
        self.turned[:] = False
        new |= jump
        moved &= ~jump
        ni = np.flatnonzero(new)
        mi = np.flatnonzero(moved)
        self.known_x[ni], self.known_y[ni] = tx[ni], ty[ni]
        dx = np.clip(tx[mi] - self.known_x[mi], -127, 127)
        dy = np.clip(ty[mi] - self.known_y[mi], -127, 127)
        self.known_x[mi] += dx
        self.known_y[mi] += dy
        body = np.empty((len(mi), 3), dtype=np.uint8)
        body[:, 0] = dx.astype(np.int8).view(np.uint8)
        body[:, 1] = dy.astype(np.int8).view(np.uint8)
        body[:, 2] = self._flags(mi)
        delta = (self._head(2, len(ni)) + np.packbits(alive).tobytes() + self._records(ni, jump) + body.tobytes()
                 + self._shot_block())
        self.prev_alive = alive.copy()
        self.spawned[:] = False
        key = None
        if want_key:
            idx = np.flatnonzero(alive)
            key = self._head(1, len(idx)) + self._records(idx) + np.uint16(0).tobytes()
        return delta, key
