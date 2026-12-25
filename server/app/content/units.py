"""Types d'unités (troupes et monstres) : une ligne de données par type (`UnitDef`).

La simulation est VECTORISÉE (numpy) : elle ne manipule pas ces objets pendant un pas, elle lit des TABLEAUX indexés
par le numéro de type (`KIND_STATS[kind, SPEED]`, `REG_COST[kind]`…). Ce module construit ces tableaux une fois, au
chargement, à partir du registre `UNITS`. Ajouter un type = ajouter un `UnitDef` à la fin de `UNITS` (son numéro est
sa position : les numéros existants ne doivent JAMAIS changer, ils circulent dans le protocole).

Rôles (`role`) : forme de l'icône du régiment (docs/HEROES_DESIGN.md § 10) — "tank" bouclier, "melee" épée,
"ranged" arc, "support" croix, "monster" pour la horde, "hero" pour le héros d'un commandant (étape H2 : un
régiment d'un seul homme, sans prix, immunisé au moral), "worker" pour l'OUVRIER d'une faction (22/12/2026 : ni soldat
ni monstre, il récolte et bâtit ; règles : content/workers.py).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np

from .abilities import TROOP_ABILITIES
from .formations import NAMES as FORM_NAMES
from .gauges import CRANS, FACTORS, GAUGE_INDEX, GAUGES
from .workers import WORKER_COST

CHARGE_MULT = 3.0              # dégâts multipliés pendant une charge (valeur par défaut d'un type)
RANGED_REACH = 60.0            # px : à partir de cette portée, une unité est un tireur (ligne de tir, cible lointaine)
MARCH_FIRE_DEFAULT = 0.5       # un tireur en marche fait moitié moins de dégâts (23/12/2026)
STD_SIZE = 40                  # effectif d'un régiment « standard » (épéistes, lanciers, archers…)


@dataclass(frozen=True)
class UnitDef:
    id: str                    # identifiant stable, en minuscules (sert aux fichiers de contenu et aux tests)
    name: str                  # nom affiché
    role: str                  # "tank" | "melee" | "ranged" | "support" | "monster"
    speed: float               # px/s
    hp: float
    dps: float                 # dégâts par seconde (continus)
    reach: float               # px : portée d'attaque
    fly: bool = False          # volant : ignore obstacles, mur des lignes et poussée de foule
    cost: float = 0.0          # prix d'un régiment complet (troupes)
    gold: float = 0.0          # or rapporté quand on le tue (monstres)
    xp: float | None = None    # XP rapportée aux héros quand on le tue (monstres ; None = autant que l'or)
    base_dmg: float = 0.0      # PV du QG perdus quand il y arrive (monstres)
    shot_period: float = 0.0   # s entre deux tirs VISIBLES (0 = pas de projectile affiché)
    charge: float = CHARGE_MULT    # dégâts multipliés pendant une charge
    morale_taken: float = 1.0      # moral perdu (morts, coups de flanc) : x 0,5 = deux fois plus solide
    bonus: dict[str, float] = field(default_factory=dict)   # contres : id du type visé -> multiplicateur de dégâts
    splash: float = 0.0        # monstres : rayon (px) du coup de zone autour de sa cible (frappe aussi les voisins)
    splash_mult: float = 0.5   # ... avec cette part de ses dégâts
    morale_hit: float = 0.0    # monstres : moral perdu PAR SECONDE par le régiment qu'il frappe (cris, écrasement)
    heal: float = 0.0          # monstres : soigne les proches (fraction des PV max par s, pas un boss)
    boss: bool = False         # boss : barre de vie publique, jamais soigné
    splits_into: str = ""      # monstres : à sa mort, se divise en `split_count` monstres de ce type
    split_count: int = 0
    zone: bool = False         # troupe : ses tirs frappent aussi les monstres de la case de la cible (x SPLASH)
    size: int = STD_SIZE       # soldats dans un régiment complet : une troupe d'élite en compte moins. PV et dégâts
                               # de chaque soldat sont multipliés par STD_SIZE / size (le régiment garde sa force)
    formations: tuple[str, ...] = ()   # formations permises (content/formations.py), la 1re = par défaut ; vide =
                                       # selon le rôle (mêlée : ligne, colonne, carré ; tir : ligne, colonne)
    # Identités de faction (17/12/2026, docs/UNITES.md § 4 bis ; règles dans sim.py) :
    kite: bool = False         # steppes : tireur monté qui recule de lui-même quand la horde s'approche (tir parthe)
    flank: float = 1.0         # steppes : x dégâts contre un monstre pris de flanc ou de dos (il regarde ailleurs)
    support: bool = False      # soutien (commissaires, crieurs…) : posté juste DERRIÈRE la ligne, l'IA ne lui fait
                               # jamais boucher une brèche
    gauge: str = ""            # jauge de son régiment (content/gauges.py) : "root" = enracinement des nains, "fury" =
                               # fureur des orcs
    root_min: int = 0          # nains : ne frappe qu'à partir de ce cran (canons : il faut les mettre en batterie)
    min_reach: float = 0.0     # px : ne vise rien de plus près (canons)
    march_fire: float | None = None    # tireur : part de ses dégâts et de sa cadence quand son régiment MARCHE (None =
                               # MARCH_FIRE_DEFAULT ; 1 = tire en courant ; 0 = arme lourde, muette en marche)
    settle: float = 0.0        # s d'immobilité avant de pouvoir tirer (fusil-mitrailleur, mortier : content/squads.py)
    burst: bool = False        # tire par COUPS (dps x shot_period toutes les shot_period s) au lieu de dégâts
                               # continus : il RECHARGE entre deux tirs. Cible = le monstre le plus proche
    own_aim: bool = False      # … sauf si la règle de sa faction la choisit (crochet `aim_burst`)
    spread: float = 1.0        # écart entre soldats du régiment, x SPACING (pièces d'artillerie plus larges)


CAVALRY = ("wedge", "line", "column")   # cavalerie de choc : en coin par défaut
TESTUDO_FORMS = ("line", "testudo", "column", "square")   # infanterie lourde de l'Empire : la tortue en plus


def unit_formations(u: UnitDef) -> tuple[str, ...]:
    """Formations permises à ce type, la première étant celle par défaut."""
    if u.formations:
        return u.formations
    if u.role in ("melee", "tank"):
        return ("line", "column", "square")
    if u.role == "ranged":
        return ("line", "column")
    return ("line",)                                     # héros, monstres


UNITS: tuple[UnitDef, ...] = (
    # 0-3 : soldats du Royaume
    UnitDef("sword", "Épéistes", "melee", 70.0, 100.0, 14.0, 22.0, cost=200.0),
    UnitDef("spear", "Lanciers", "melee", 65.0, 110.0, 11.0, 30.0, cost=200.0,
            bonus={"orc": 1.5}),                       # les lanciers tiennent les gros monstres à distance
    UnitDef("archer", "Archers", "ranged", 70.0, 60.0, 5.25, 200.0, cost=250.0, shot_period=1.2,
            size=30),                                  # fiche du 15/12 : 30 archers de 80 PV, portée 200
    UnitDef("mage", "Mages", "ranged", 60.0, 50.0, 5.0, 180.0, cost=300.0, shot_period=1.5,
            size=15, zone=True),   # zone : SPLASH
    # 4-7 : monstres (numéros inchangés depuis la v1 : protocole)
    UnitDef("rat", "Rat", "monster", 95.0, 18.0, 4.0, 18.0, gold=1.0, base_dmg=1.0),           # nombreux, fragiles
    UnitDef("goblin", "Gobelin", "monster", 75.0, 45.0, 7.0, 20.0, gold=2.0, base_dmg=2.0),
    UnitDef("orc", "Orc", "monster", 55.0, 180.0, 16.0, 26.0, gold=5.0, base_dmg=5.0),          # costaud
    # Volant de HARCÈLEMENT (17/12) : peu nombreux (dès la vague 6), résistants, ils survolent la ligne pour s'en
    # prendre aux TIREURS de l'arrière ; ils ne sont plus la force de frappe contre le QG (ils n'y vont que s'il n'y a
    # plus aucun soldat en ligne). Avant : 30 PV, 5 dps, 2 or, 2 PV de QG, jusqu'à 35 % d'une vague.
    UnitDef("bat", "Chauve-souris", "monster", 90.0, 150.0, 10.0, 18.0, fly=True, gold=8.0, base_dmg=4.0),
    # 8 : Royaume (étape 4a) ; 9-11 : Nains
    UnitDef("knight", "Cavaliers", "melee", 115.0, 130.0, 10.0, 58.0, cost=350.0,
            charge=5.0, size=15, formations=CAVALRY),  # rapide, charge dévastatrice, moyen ensuite
    UnitDef("warden", "Gardiens au pavois", "tank", 45.0, 230.0, 7.0, 24.0, cost=250.0,
            morale_taken=0.5, size=30, gauge="root"),     # très lent, moral solide
    UnitDef("axe", "Brise-fer", "melee", 62.0, 95.0, 22.0, 55.0, cost=250.0,
            bonus={"orc": 1.3}, gauge="root"),            # hache à deux mains : gros dégâts, peu de défense
    UnitDef("gun", "Arquebusiers", "ranged", 55.0, 70.0, 7.0, 450.0, cost=300.0, shot_period=5.0,
            burst=True, bonus={"orc": 2.0}, size=30, gauge="root"),   # une balle, puis 5 s à recharger (24/12)
    # 12 : le HÉROS de chaque commandant (étape H2) : régiment d'un seul homme, pas de prix, pas de charge, aucun
    # moral perdu (il ne se débande jamais). Stats du héros « socle » au niveau 1 ; croissance par niveau, armure,
    # régén. : content/heroes.py (étape H3), appliquées par sim.py en multiplicateurs par unité.
    UnitDef("hero", "Héros", "hero", 95.0, 900.0, 30.0, 26.0, charge=1.0, morale_taken=0.0),
    # 13-18 : bestiaire (étape 4c). Monstres seulement : numéros à la suite du héros, protocole inchangé.
    UnitDef("shaman", "Chaman gobelin", "monster", 65.0, 70.0, 3.0, 20.0, gold=4.0, base_dmg=3.0,
            heal=0.06),                                # soigne la horde autour de lui : à tuer en premier
    UnitDef("troll", "Troll briseur", "monster", 42.0, 700.0, 28.0, 30.0, gold=15.0, base_dmg=12.0,
            splash=45.0, morale_hit=2.5),              # écrase les rangs : coup de zone, le régiment perd du moral
    UnitDef("spitter", "Cracheur", "monster", 62.0, 40.0, 6.0, 160.0, gold=3.0, base_dmg=2.0,
            shot_period=1.6),                          # tire de loin (porte plus loin que les lanciers)
    UnitDef("mother", "Mère-Gelée", "monster", 32.0, 12000.0, 45.0, 42.0, gold=80.0, base_dmg=40.0, splash=70.0,
            morale_hit=3.0, boss=True, splits_into="jelly", split_count=8),   # boss : meurt en une nuée de gelées
    UnitDef("jelly", "Gelée mère", "monster", 70.0, 140.0, 9.0, 22.0, gold=3.0, base_dmg=3.0),
    UnitDef("warlord", "Seigneur de guerre", "monster", 40.0, 9000.0, 70.0, 34.0, gold=100.0, base_dmg=50.0,
            splash=60.0, morale_hit=4.0, boss=True),   # boss : gros dégâts, terrorise les régiments
    # 19-23 : ELFES (15/12/2026, fiche des unités) : petits régiments, forts et distants. Les stats sont celles de la
    # fiche, par soldat ; on stocke hp et dps x size / 40 (le moteur les remultiplie par 40 / size).
    UnitDef("sentinel", "Sentinelles", "ranged", 75.0, 55.0, 11.0, 260.0, cost=400.0, shot_period=1.6,
            bonus={"bat": 1.5}, size=20),              # archers longs, redoutables contre les volants
    UnitDef("blade", "Gardes-lames", "melee", 95.0, 95.0, 13.0, 24.0, cost=350.0, size=20),   # duellistes rapides
    UnitDef("watcher", "Veilleurs", "ranged", 80.0, 56.25, 6.75, 200.0, cost=380.0, shot_period=1.2, size=15),
    UnitDef("arcanist", "Arcanistes", "ranged", 62.0, 47.5, 5.25, 180.0, cost=450.0, shot_period=1.8, size=10,
            zone=True),                                # mages de zone
    UnitDef("stag", "Chevaucheurs de cerf", "melee", 125.0, 87.0, 9.0, 24.0, cost=400.0, charge=6.0, size=12,
            formations=CAVALRY),
    # 24-28 : ARMÉE MODERNE : armes à feu, mitraille, blindé
    UnitDef("pistol", "Pistoliers", "ranged", 75.0, 63.75, 9.0, 120.0, cost=250.0, shot_period=0.8, size=30),
    # Armée moderne revue le 23/12/2026 : des ESCOUADES de plusieurs types (content/squads.py). Prix et effectif = ceux
    # de l'escouade dont le type est le porteur ; PV et dps = valeur d'UN soldat x effectif / 40. Les pistoliers (24) ne
    # sont plus formés nulle part : le sergent (63) les remplace.
    UnitDef("smg", "Mitrailleurs légers", "ranged", 76.0, 45.0, 7.5, 110.0, cost=280.0, shot_period=0.3, size=10,
            march_fire=1.0, gauge="ammo"),
    UnitDef("hmg", "Fusils-mitrailleurs", "ranged", 62.0, 34.0, 9.0, 240.0, cost=320.0, shot_period=0.2, size=8,
            march_fire=0.0, settle=1.0, gauge="ammo"),
    UnitDef("grenadier", "Grenadiers", "ranged", 68.0, 37.5, 6.25, 170.0, cost=380.0, shot_period=1.8, size=10,
            zone=True),
    UnitDef("tank", "Chars", "ranged", 50.0, 112.5, 5.25, 240.0, cost=600.0, shot_period=1.5, morale_taken=0.4,
            bonus={"orc": 1.5}, size=3, gauge="ammo", spread=2.5),
    # 29-33 : HORDE ORQUE (15/12/2026) : charge énorme, tireurs médiocres, forts quand leur FUREUR est montée. Stats
    # « par soldat telles que le jeu les applique », stockées divisées par 40 / size comme les elfes.
    UnitDef("grunt", "Brutes", "melee", 65.0, 120.0, 16.0, 24.0, cost=220.0, charge=4.0, morale_taken=0.7,
            gauge="fury"),
    UnitDef("wolf", "Chevaucheurs de loups", "melee", 125.0, 112.5, 10.5, 24.0, cost=350.0, charge=6.0, size=15,
            formations=CAVALRY, gauge="fury"),
    UnitDef("javelin", "Lanceurs de javelots", "ranged", 65.0, 60.0, 10.5, 140.0, cost=260.0, shot_period=1.0,
            size=30, gauge="fury"),
    UnitDef("ogre", "Ogres", "tank", 50.0, 140.0, 6.0, 28.0, cost=450.0, morale_taken=0.5, size=8, gauge="fury"),
    UnitDef("warshaman", "Chamans de guerre", "ranged", 60.0, 37.5, 5.0, 170.0, cost=420.0, shot_period=1.8, size=10,
            zone=True, gauge="fury"),
    # 34-38 : MORTS-VIVANTS : peu chers, presque jamais de panique ; les nécromanciens soutiennent de loin
    UnitDef("skeleton", "Squelettes", "melee", 68.0, 60.0, 10.0, 22.0, cost=150.0, morale_taken=0.25),
    UnitDef("bonespear", "Lanciers squelettes", "melee", 64.0, 55.0, 9.0, 32.0, cost=170.0, morale_taken=0.25,
            bonus={"orc": 1.4}),
    UnitDef("ghoul", "Goules", "melee", 105.0, 70.0, 8.0, 22.0, cost=300.0, charge=4.0, size=20),
    UnitDef("revenant", "Revenants", "tank", 52.0, 123.75, 5.25, 26.0, cost=380.0, morale_taken=0.0, size=15),
    UnitDef("necromancer", "Nécromanciens", "ranged", 62.0, 35.0, 4.5, 190.0, cost=420.0, shot_period=1.8, size=10,
            zone=True),
    # 39-43 : EMPIRE DU SOLEIL : tension et révoltes (content/factions/empire.py). `base_dmg` = PV du QG perdus quand un
    # RÉVOLTÉ y arrive (seuls les types qui ont une tension se révoltent).
    UnitDef("legionary", "Légionnaires", "tank", 60.0, 150.0, 15.0, 24.0, cost=260.0, morale_taken=0.6,
            formations=TESTUDO_FORMS, gauge="tension", base_dmg=1.0),
    UnitDef("auxiliary", "Archers auxiliaires", "ranged", 68.0, 45.0, 4.5, 190.0, cost=250.0, shot_period=1.2, size=30,
            gauge="tension", base_dmg=1.0),
    UnitDef("ballista", "Balistes", "ranged", 40.0, 80.0, 12.0, 380.0, cost=450.0, shot_period=2.5, size=8,
            gauge="tension", march_fire=0.0, base_dmg=1.0),
    UnitDef("cataphract", "Cataphractaires", "melee", 100.0, 114.0, 8.4, 24.0, cost=420.0, charge=5.0,
            morale_taken=0.8, size=12, formations=CAVALRY),    # retirés de l'Empire le 23/12/2026 (numéro gardé)
    UnitDef("praetorian", "Prétoriens", "melee", 58.0, 100.0, 10.0, 24.0, cost=380.0, morale_taken=0.5, size=20,
            formations=TESTUDO_FORMS, bonus={"legionary": 1.5, "auxiliary": 1.5, "ballista": 1.5}),  # les révoltés
    # 44-48 : CLANS DES STEPPES (23/12/2026, docs/FICHES_FACTIONS.md § 5) : toute l'armée est montée. Élan (jauge),
    # tir en marche, recul automatique des tireurs (`kite`), flancs ; règles : content/factions/steppes.py.
    UnitDef("hunter", "Éclaireurs", "ranged", 115.0, 53.125, 5.0, 160.0, cost=220.0, shot_period=1.2, size=25,
            kite=True, march_fire=1.0, gauge="momentum"),
    UnitDef("horsearcher", "Archers à cheval", "ranged", 120.0, 45.0, 6.0, 170.0, cost=350.0, shot_period=1.0, size=20,
            kite=True, flank=1.5, march_fire=1.0, gauge="momentum"),
    UnitDef("lightlancer", "Lanciers légers", "melee", 95.0, 60.0, 8.25, 34.0, cost=230.0, charge=4.0, size=30,
            formations=CAVALRY, flank=1.5, gauge="momentum"),
    UnitDef("kheshig", "Gardes du khan", "melee", 115.0, 90.0, 7.8, 24.0, cost=400.0, charge=5.0, size=12,
            formations=CAVALRY, flank=1.5, gauge="momentum"),
    UnitDef("windshaman", "Chamans du vent", "ranged", 75.0, 37.5, 4.0, 170.0, cost=420.0, shot_period=1.6, size=10,
            zone=True, kite=True, march_fire=1.0, gauge="momentum"),
    # 49-50 : bêtes sauvages de la horde (17/12/2026, sprites PunyMonsters, CC0). Monstres « spéciaux » lâchés au fil
    # de la vague (sim.wave_special) : le LOUP court vite (premier au contact, il ronge les flancs avant le gros de
    # la horde), l'ARAIGNÉE est fragile mais mord fort (à tuer avant qu'elle n'atteigne les rangs).
    UnitDef("warg", "Loup", "monster", 125.0, 60.0, 8.0, 20.0, gold=3.0, base_dmg=3.0),
    UnitDef("spider", "Araignée", "monster", 85.0, 35.0, 10.0, 18.0, gold=2.0, base_dmg=2.0),
    # 51-58 : OUVRIERS, un par faction (22/12/2026), dans l'ordre de sim.FACTIONS. Mêmes statistiques pour tous
    # (premier jet) : ils ne se battent pas, et une bête qui les attrape les tue vite.
    *(UnitDef(i, n, "worker", 100.0, 80.0, 0.0, 20.0, cost=WORKER_COST, size=1) for i, n in (
        ("peasant", "Paysans"), ("miner", "Mineurs nains"), ("gatherer", "Cueilleurs sylvains"),
        ("sapper", "Sapeurs"), ("peon", "Péons"), ("thrall", "Serfs squelettes"), ("fabri", "Bâtisseurs"),
        ("nomad", "Nomades"))),
    # 59 : ARCHER SQUELETTE (23/12/2026) : le tir anti-volants des morts-vivants dès le niveau 1 (les nécromanciens ne
    # viennent qu'au niveau 2). Peu cher, fragile ; il se relève comme les autres os.
    UnitDef("bonearcher", "Archers squelettes", "ranged", 66.0, 33.75, 3.75, 170.0, cost=220.0, shot_period=1.6,
            morale_taken=0.25, size=30),
    # 60-62 : nains (23/12/2026, docs/FACTIONS.md). Marteliers : chaque coup touche toute la case de la cible (nuées).
    # Ingénieurs : tir court, ils posent des barricades. Canons : 4 pièces, tir de zone lointain, muets de près et tant
    # qu'ils ne sont pas en batterie (cran 1).
    UnitDef("hammer", "Marteliers", "melee", 52.0, 130.0, 9.0, 50.0, cost=380.0, morale_taken=0.7, size=20, zone=True,
            gauge="root"),
    UnitDef("engineer", "Ingénieurs", "ranged", 58.0, 60.0, 6.0, 170.0, cost=320.0, shot_period=1.8, morale_taken=0.8,
            size=20, gauge="root"),
    UnitDef("cannon", "Canons", "ranged", 30.0, 60.0, 11.0, 480.0, cost=500.0, shot_period=3.0, morale_taken=0.3,
            size=4, zone=True, formations=("line",), gauge="root", root_min=1, min_reach=130.0, spread=2.5),
    # 63-72 : RÉSERVÉS (23/12/2026, docs/FICHES_FACTIONS.md) : une place par unité nouvelle des sept fiches. Ébauches :
    # elles ne sont dans aucune caserne tant que le chantier de leur faction ne les a pas finies.
    # 63-66 : armée moderne (codée) : sergent (bonus d'escouade), fusilier, tireur d'élite, servant de mortier
    UnitDef("sergeant", "Sergents", "ranged", 76.0, 40.0, 4.5, 120.0, cost=220.0, shot_period=0.4, size=10,
            march_fire=1.0),
    UnitDef("rifleman", "Fusiliers", "ranged", 66.0, 37.5, 5.5, 220.0, cost=220.0, shot_period=0.8, size=10,
            gauge="ammo"),
    UnitDef("sniper", "Tireurs d'élite", "ranged", 62.0, 18.0, 12.0, 480.0, cost=380.0, shot_period=3.5, size=6,
            march_fire=0.0, burst=True, own_aim=True, gauge="ammo"),
    UnitDef("mortar", "Mortiers", "ranged", 55.0, 24.0, 6.5, 560.0, cost=450.0, shot_period=4.0, size=8, zone=True,
            march_fire=0.0, settle=5.0, burst=True, own_aim=True, min_reach=250.0,
            gauge="ammo"),
    UnitDef("commissar", "Commissaires", "melee", 62.0, 36.0, 4.0, 24.0, cost=300.0, size=8, support=True),
    UnitDef("crier", "Crieurs", "ranged", 60.0, 24.0, 1.6, 120.0, cost=320.0, shot_period=1.5, size=8,
            support=True),
    UnitDef("cleric", "Clercs", "ranged", 60.0, 39.0, 2.4, 140.0, cost=380.0, shot_period=1.6, size=12),
    UnitDef("treewarden", "Gardiens de l'arbre", "ranged", 65.0, 40.0, 2.0, 140.0, cost=420.0, shot_period=1.6,
            size=10),
    UnitDef("lasso", "Lanceurs de lasso", "ranged", 110.0, 48.0, 3.0, 90.0, cost=380.0, shot_period=1.4, size=12,
            kite=True, march_fire=1.0, gauge="momentum"),       # steppes : immobilise les gros
    UnitDef("drummer", "Tambours de guerre", "ranged", 60.0, 30.0, 1.6, 80.0, cost=300.0, shot_period=1.5, size=8,
            gauge="fury"),                             # orcs : 8 joueurs de 150 PV, retiennent la fureur autour d'eux
    # 73-74 : NIDS (24/12/2026, content/nests.py) : le nid est un monstre immobile et sans attaque (son butin va à tous
    # les commandants, hors du partage habituel) ; la reine, mini-boss, en sort s'il n'est pas rasé à temps.
    UnitDef("nest", "Nid", "monster", 0.0, 1400.0, 0.0, 20.0),
    UnitDef("queen", "Reine araignée", "monster", 48.0, 3500.0, 40.0, 38.0, gold=50.0, base_dmg=25.0, splash=55.0,
            morale_hit=2.5, boss=True, splits_into="spider", split_count=10),
    # 75 : COLOSSE DE PIERRE (24/12/2026, docs/FICHES_BOSS.md) : face, dos et attaques dans content/bossattacks.py
    UnitDef("colossus", "Colosse de pierre", "monster", 41.7, 14000.0, 45.0, 56.0, gold=90.0, base_dmg=45.0,
            splash=60.0, boss=True),
    # 76 : VER DES SABLES (§ 2) : sa vitesse est celle de SOUS TERRE, dehors il est immobile (content/sandworm.py)
    UnitDef("sandworm", "Ver des sables", "monster", 150.0, 10860.0, 45.0, 58.0, gold=110.0, base_dmg=50.0,
            splash=50.0, boss=True),
    # 77-79 : ROI-LICHE (§ 3, content/lich.py), ses reliquaires (immobiles, sans attaque) et ceux qu'il relève
    UnitDef("lich", "Roi-liche", "monster", 50.0, 12857.0, 40.0, 40.0, gold=140.0, base_dmg=60.0, splash=45.0,
            morale_hit=2.0, boss=True),
    UnitDef("phylactery", "Reliquaire", "monster", 0.0, 2286.0, 0.0, 20.0, gold=40.0),
    UnitDef("risen", "Squelette relevé", "monster", 70.0, 45.0, 5.0, 22.0, gold=1.0, base_dmg=2.0),
    # 80 : DRAGON DE CENDRE (§ 4, content/dragon.py), boss final : sa vitesse est celle de sa marche
    UnitDef("dragon", "Dragon de cendre", "monster", 60.0, 20000.0, 45.0, 60.0, gold=200.0, base_dmg=60.0,
            splash=60.0, morale_hit=2.0, boss=True),
    # 81-83 : MONSTRES À PARTICULARITÉ (25/12/2026, docs/FICHES_BESTIAIRE.md étape 1, règles dans content/mobs.py)
    UnitDef("pavise", "Porte-pavois", "monster", 45.0, 457.0, 10.0, 22.0, gold=20.0, base_dmg=8.0),
    UnitDef("boar", "Sanglier de guerre", "monster", 75.0, 314.0, 12.0, 24.0, gold=14.0, base_dmg=6.0),
    UnitDef("swamp", "Troll des marais", "monster", 45.0, 1000.0, 26.0, 30.0, gold=40.0, base_dmg=15.0, splash=40.0,
            morale_hit=1.5),
    # 84-86 : ceux qui s'en prennent aux murailles (étape 2, règles dans content/raiders.py)
    UnitDef("gobsapper", "Sapeur gobelin", "monster", 90.0, 57.0, 0.0, 20.0, gold=6.0, base_dmg=10.0),
    UnitDef("prowler", "Rôdeur", "monster", 85.0, 129.0, 13.0, 24.0, gold=10.0, base_dmg=4.0),
    UnitDef("orcballista", "Baliste orque", "monster", 34.0, 800.0, 4.0, 26.0, gold=45.0, base_dmg=15.0),
    # 87-88 : spectre (la nuit), chevaliers noirs par blocs de 12 (étape 3, règles dans content/dark.py)
    UnitDef("spectre", "Spectre", "monster", 60.0, 200.0, 5.0, 26.0, gold=12.0, base_dmg=4.0, morale_hit=0.8),
    UnitDef("darkknight", "Chevalier noir", "monster", 46.0, 430.0, 11.0, 40.0, gold=22.0, base_dmg=8.0),
)

NK = len(UNITS)
KIND_INDEX: dict[str, int] = {u.id: i for i, u in enumerate(UNITS)}
MONSTER_KINDS = tuple(i for i, u in enumerate(UNITS) if u.role == "monster")
WORKER_KINDS = tuple(i for i, u in enumerate(UNITS) if u.role == "worker")
HERO_KIND = KIND_INDEX["hero"]         # type du héros (12) : un régiment d'un seul homme par commandant

# Tableaux lus par la simulation (une ligne / case par type)
SPEED, HP, DPS, REACH, FLY = range(5)


# Force des monstres (réglage de difficulté, 12/12/2026) : PV et dégâts des monstres, boss compris. Les variables
# d'environnement servent au banc (tools.bench) pour chercher la bonne valeur sans toucher au code.
MONSTER_HP_MULT = float(os.environ.get("MONSTER_HP_MULT", 3.5))
MONSTER_DPS_MULT = float(os.environ.get("MONSTER_DPS_MULT", 2.75))
# Vitesse de déplacement (15/12/2026 : le jeu allait trop vite, pas le temps de faire une stratégie) : multiplicateur
# sur la vitesse de chaque type, monstres d'un côté, troupes et héros de l'autre. 1.0 = vitesses du registre.
# Ces quatre réglages ne sont que les VALEURS PAR DÉFAUT des paramètres de partie (sim.Settings) : KIND_STATS ci-dessous
# est « brut » ; chaque partie en tire sa copie réglée avec `tuned_stats` (World.ks).
MONSTER_SPEED_MULT = float(os.environ.get("MONSTER_SPEED_MULT", 0.6))
TROOP_SPEED_MULT = float(os.environ.get("TROOP_SPEED_MULT", 0.8))




def _hp(u: UnitDef) -> float:
    return u.hp * _power(u)


def _dps(u: UnitDef) -> float:
    return u.dps * _power(u)


def _power(u: UnitDef) -> float:
    """Multiplicateur de PV et de dégâts d'un soldat dont le régiment compte moins que STD_SIZE (troupes seulement)."""
    return 1.0 if u.role in ("monster", "hero", "worker") else STD_SIZE / u.size


KIND_STATS = np.array([[u.speed, _hp(u), _dps(u), u.reach, float(u.fly)] for u in UNITS],
                      dtype=np.float64)
ZONE = np.array([u.zone for u in UNITS])      # troupes dont les tirs font des dégâts de zone
IS_MONSTER = np.array([u.role == "monster" for u in UNITS])
# Jauge de chaque type (-1 = aucune), part des dégâts d'un tireur en marche
KIND_GAUGE = np.array([GAUGE_INDEX.get(u.gauge, -1) for u in UNITS], dtype=np.int64)
ROOTS = np.array([u.gauge == "root" for u in UNITS])            # nains : enracinement
FURY = np.array([u.gauge == "fury" for u in UNITS])             # orcs : fureur
MARCH_FIRE = np.array([1.0 if u.role != "ranged" else MARCH_FIRE_DEFAULT if u.march_fire is None else u.march_fire
                       for u in UNITS])


def _gauge_tables() -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Seuils [type, cran - 1] (infini = pas de cran) et multiplicateurs {facteur: [type, cran]}."""
    at = np.full((NK, CRANS), np.inf)
    tables = {f: np.ones((NK, CRANS + 1)) for f in FACTORS}
    for k in np.flatnonzero(KIND_GAUGE >= 0):
        g = GAUGES[KIND_GAUGE[k]]
        at[k, :len(g.at)] = g.at
        for f in FACTORS:
            v = getattr(g, f)
            tables[f][k, :len(v)] = v
    return at, tables


GAUGE_AT, GAUGE_MULT = _gauge_tables()
ROOT_MIN = np.array([u.root_min for u in UNITS], dtype=np.int64)
MIN_REACH = np.array([u.min_reach for u in UNITS])
KIND_SPREAD = np.array([u.spread for u in UNITS])
SETTLE = np.array([u.settle for u in UNITS])
BURST = np.array([u.burst for u in UNITS])
OWN_AIM = np.array([u.own_aim for u in UNITS])


def tuned_stats(monster_hp: float, monster_dps: float, monster_speed: float, troop_speed: float) -> np.ndarray:
    """Copie de KIND_STATS réglée pour une partie : PV, dégâts et vitesse des monstres, vitesse des troupes (héros
    compris). C'est la table que lit la simulation (`World.ks`)."""
    ks = KIND_STATS.copy()
    ks[IS_MONSTER, HP] *= monster_hp
    ks[IS_MONSTER, DPS] *= monster_dps
    ks[IS_MONSTER, SPEED] *= monster_speed
    ks[~IS_MONSTER, SPEED] *= troop_speed
    return ks


KIND_ABILITIES = [TROOP_ABILITIES.get(u.id, ()) for u in UNITS]     # compétences par type (content/abilities.py)
KIND_SIZE = np.array([u.size for u in UNITS], dtype=np.int64)     # soldats d'un régiment complet, par type
KIND_FORMS = [tuple(FORM_NAMES.index(f) for f in unit_formations(u)) for u in UNITS]   # permises, défaut en tête
KIND_FORM = np.array([f[0] for f in KIND_FORMS], dtype=np.int64)  # formation par défaut de chaque type
REG_COST = np.array([u.cost for u in UNITS])
GOLD_BY_KIND = np.array([u.gold for u in UNITS])
XP_BY_KIND = np.array([u.gold if u.xp is None else u.xp for u in UNITS])     # partagée comme l'or (étape H3)
SPLASH_R = np.array([u.splash for u in UNITS])
SPLASH_MULT = np.array([u.splash_mult for u in UNITS])
MORALE_HIT = np.array([u.morale_hit for u in UNITS])
HEAL_RATE = np.array([u.heal for u in UNITS])
IS_BOSS = np.array([u.boss for u in UNITS])
BOSS_KINDS = tuple(i for i, u in enumerate(UNITS) if u.boss)
SPLIT_KIND = np.array([KIND_INDEX.get(u.splits_into, -1) for u in UNITS], dtype=np.int64)
SPLIT_COUNT = np.array([u.split_count for u in UNITS], dtype=np.int64)
BASE_DMG = np.array([u.base_dmg for u in UNITS])
SHOT_PERIOD = np.array([u.shot_period for u in UNITS])
KIND_CHARGE = np.array([u.charge for u in UNITS])
MORALE_TAKEN = np.array([u.morale_taken for u in UNITS])
KITE = np.array([u.kite for u in UNITS])                 # identités de faction (lues par sim.py)
FLANK_MULT = np.array([u.flank for u in UNITS])
SUPPORT = np.array([u.support for u in UNITS])           # soutien : derrière la ligne
BONUS = np.ones((NK, NK))                              # BONUS[attaquant, cible]
for _a, _u in enumerate(UNITS):
    for _target, _mult in _u.bonus.items():
        BONUS[_a, KIND_INDEX[_target]] = _mult


def validate() -> list[str]:
    """Erreurs de cohérence du registre (vide = tout va bien). Appelée par les tests."""
    errors = []
    ids = [u.id for u in UNITS]
    if len(set(ids)) != len(ids):
        errors.append("identifiants en double")
    for u in UNITS:
        if u.role not in ("tank", "melee", "ranged", "support", "monster", "hero", "worker"):
            errors.append(f"{u.id} : rôle inconnu {u.role!r}")
        still = u.id in ("nest", "phylactery")
        if not u.name or (u.speed <= 0 and not still) or u.hp <= 0 or u.dps < 0 or u.reach <= 0:
            errors.append(f"{u.id} : statistiques invalides")
        if (u.role in ("monster", "hero")) != (u.cost == 0):
            errors.append(f"{u.id} : une troupe a un prix, un monstre ou un héros n'en a pas")
        if u.role != "monster" and u.xp:
            errors.append(f"{u.id} : seul un monstre rapporte de l'XP")
        if u.role == "hero" and (u.gold or u.base_dmg or u.fly):
            errors.append(f"{u.id} : un héros ne rapporte pas d'or, ne frappe pas le QG et ne vole pas")
        if u.role != "monster" and (u.splash or u.morale_hit or u.heal or u.boss or u.splits_into):
            errors.append(f"{u.id} : coup de zone, soin, boss et division sont réservés aux monstres")
        if bool(u.splits_into) != (u.split_count > 0) or (u.splits_into and u.splits_into not in KIND_INDEX):
            errors.append(f"{u.id} : division incohérente")
        if u.role != "monster" and (u.role == "ranged") != (u.reach >= RANGED_REACH):
            errors.append(f"{u.id} : rôle et portée incohérents (tireur = portée >= {RANGED_REACH:.0f})")
        if not 1 <= u.size <= STD_SIZE:
            errors.append(f"{u.id} : effectif de régiment invalide ({u.size})")
        errors += [f"{u.id} : contre vers un type inconnu {t!r}" for t in u.bonus if t not in KIND_INDEX]
        forms = unit_formations(u)
        if len(set(forms)) != len(forms) or not set(forms) <= set(FORM_NAMES):
            errors.append(f"{u.id} : formations invalides {forms!r}")
        if u.role in ("monster", "hero") and (u.kite or u.flank != 1.0 or u.support or u.gauge):
            errors.append(f"{u.id} : les identités de faction sont réservées aux troupes")
        if u.kite and u.role != "ranged":
            errors.append(f"{u.id} : seul un tireur fait du tir parthe")
        if u.flank < 1.0:
            errors.append(f"{u.id} : bonus de flanc < 1")
        if u.gauge and u.gauge not in GAUGE_INDEX:
            errors.append(f"{u.id} : jauge inconnue {u.gauge!r}")
        if u.march_fire is not None and (u.role != "ranged" or not 0 <= u.march_fire <= 1):
            errors.append(f"{u.id} : tir en marche invalide")
        if (u.settle or u.burst) and u.role != "ranged" or u.settle < 0 or (u.burst and not u.shot_period) \
                or (u.own_aim and not u.burst):
            errors.append(f"{u.id} : mise en place ou tir par coups invalides")
        if u.root_min and not u.gauge or not 0 <= u.min_reach < u.reach or u.spread < 1.0:
            errors.append(f"{u.id} : enracinement, portée minimale ou écart invalides")
        if u.role in ("monster", "hero") and forms != ("line",):
            errors.append(f"{u.id} : un monstre ou un héros n'a pas de formation")
    return errors
