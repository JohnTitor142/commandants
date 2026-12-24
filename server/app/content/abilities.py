"""Compétences de TROUPE (étape H6, 2e moitié) : données. Chaque type d'unité en déclare jusqu'à 4, sur les touches
physiques Z X C V du sous-groupe actif. Toutes sont des EFFETS TEMPORAIRES sur le régiment (multiplicateurs d'attaque,
de dégâts reçus et de vitesse, pendant `duration` secondes) ou instantanés (`morale`, coup, salve, barricade), avec un
temps de recharge. Une compétence `spend` CONSOMME l'enracinement des nains : plus de crans, plus elle est forte.

Chaque type a pour l'instant UNE compétence, la sienne (case 1, Z) : plus de compétence commune à toutes les troupes
depuis le 23/12/2026 (« Serrez les rangs » leur ôtait toute identité). Un régiment MIXTE n'en a donc aucune.
Un régiment ne porte qu'un effet temporaire à la fois.
Ajouter une compétence = une ligne dans TROOP_ABILITIES (clé = identifiant du type, voir units.py).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TroopAbility:
    id: str
    name: str
    desc: str
    cooldown: float            # s avant de pouvoir la relancer (compté dès le lancement)
    duration: float = 0.0      # s d'effet (0 = instantané)
    atk: float = 1.0           # x dégâts infligés pendant l'effet
    taken: float = 1.0         # x dégâts reçus (0,5 = deux fois plus solide)
    speed: float = 1.0         # x vitesse de marche
    morale: float = 0.0        # moral rendu tout de suite (jusqu'au maximum du régiment)
    # Effets instantanés (nains, 23/12/2026) ; refusés, sans rien dépenser, si aucun monstre n'est touché
    spend: bool = False        # remet l'enracinement à zéro ; dégâts, recul et salve x (1 + crans)
    zone: float = 0.0          # px : frappe les monstres à cette distance du premier rang
    cone: float = 0.0          # px : frappe les monstres devant le régiment, en éventail (CONE_HALF dans sim.py)
    damage: float = 0.0        # dégâts à chaque monstre frappé (régiment au complet)
    knock: float = 0.0         # px de recul (sauf les boss)
    slow: float = 1.0          # x vitesse des monstres frappés...
    slow_time: float = 0.0     # ... pendant tant de secondes
    salvo: float = 0.0         # un tir par soldat = tant de secondes de ses dégâts, sur les plus robustes à portée
    wall: int = 0              # tronçons de barricade posés au point visé, en travers
    range: float = 0.0         # px : portée d'une compétence visée au sol (0 = pas de cible à choisir)
    radius: float = 0.0        # px : rayon de la zone visée (cercle montré pendant la visée)
    ammo: float = 0.0          # munitions dépensées (armée moderne) ; refusée s'il en reste moins
    line: float = 0.0          # px : demi-largeur du couloir touché, du régiment au bout de sa portée (visée en ligne)
    ally: bool = False         # se vise sur un de MES régiments (Répression), pas sur le sol
    rule: str = ""             # règle de faction qui exécute la compétence (content/factions/, crochet `ability`)

    @property
    def instant(self) -> bool:
        return bool(self.zone or self.cone or self.salvo or self.wall or self.rule)


TROOP_ABILITIES: dict[str, tuple[TroopAbility, ...]] = {
    "sword": (TroopAbility("bulwark", "Rempart", "8 s : le régiment reçoit moitié moins de dégâts.",
                           cooldown=40, duration=8, taken=0.5),),
    "spear": (TroopAbility("pikes", "Piques en avant", "6 s : dégâts x 1,6.",
                           cooldown=35, duration=6, atk=1.6),),
    "archer": (TroopAbility("volley", "Salve rapide", "5 s : cadence de tir doublée.",
                            cooldown=30, duration=5, atk=2.0),),
    "mage": (TroopAbility("overload", "Surcharge arcanique", "5 s : dégâts x 2,5.",
                          cooldown=45, duration=5, atk=2.5),),
    "cleric": (TroopAbility("prayer", "Prière", "6 s : rend 20 % de leurs PV à vos clercs, "
                            "et 10 % à chaque régiment lié.",
                            cooldown=35, duration=6, rule="royaume"),),
    "knight": (TroopAbility("gallop", "Galop", "5 s : vitesse x 1,6.",
                            cooldown=30, duration=5, speed=1.6),),
    "warden": (TroopAbility("shield_wall", "Mur de boucliers", "10 s : dégâts reçus x 0,35, mais vitesse x 0,5.",
                            cooldown=40, duration=10, taken=0.35, speed=0.5),),
    # Nains (23/12/2026, docs/FACTIONS.md)
    "axe": (TroopAbility("thunderclap", "Coup de tonnerre", "Dépense les crans : blesse et repousse les monstres "
                         "devant la ligne, de x 1 (aucun cran) à x 4 (3 crans).",
                         cooldown=25, spend=True, zone=90, damage=60, knock=35),),
    "gun": (TroopAbility("salvo", "Salve", "Dépense les crans : un tir massif sur les plus robustes à portée, "
                         "de x 1 (aucun cran) à x 4 (3 crans).",
                         cooldown=25, spend=True, salvo=4),),
    "hammer": (TroopAbility("shockwave", "Onde de choc", "Les monstres autour sont blessés et deux fois plus lents "
                            "(marche et coups) pendant 5 s.",
                            cooldown=30, zone=130, damage=40, slow=0.5, slow_time=5),),
    "engineer": (TroopAbility("barricade", "Barricade", "Cliquez où la poser : un mur de 160 px qui arrête les "
                              "monstres au sol pendant 45 s.",
                              cooldown=30, wall=5, range=260),),
    "cannon": (TroopAbility("grapeshot", "Mitraille", "Tir à bout portant : tout ce qui est devant les canons, à "
                            "moins de 230 px, est blessé et repoussé. Marche même sans être en batterie.",
                            cooldown=20, cone=230, damage=150, knock=50),),
    # Elfes (23/12/2026, docs/FICHES_FACTIONS.md § 4) : la marque ; tout est exécuté par content/factions/elfes.py
    "watcher": (TroopAbility("designate", "Désigner", "Cliquez une zone : tous les monstres du cercle sont marqués "
                             "pendant 8 s. Les tireurs elfes visent d'abord les marqués.",
                             cooldown=20, range=350, radius=120, rule="elfes"),),
    "sentinel": (TroopAbility("precision", "Tir de précision", "Un tir chacune, dégâts x 4, seulement sur des monstres "
                              "marqués à portée.",
                              cooldown=25, rule="elfes"),),
    "arcanist": (TroopAbility("detonation", "Détonation", "Toutes les marques à moins de 260 px éclatent et "
                              "disparaissent : chacune blesse à 40 px autour (4 éclats au plus par monstre).",
                              cooldown=30, rule="elfes"),),
    "blade": (TroopAbility("blade_dance", "Danse des lames", "6 s : vitesse x 1,5, dégâts x 1,4 ; + 0,5 s par monstre "
                           "marqué tué (12 s au plus).",
                           cooldown=35, duration=6, atk=1.4, speed=1.5, rule="elfes"),),
    "stag": (TroopAbility("ghost_charge", "Charge fantôme", "5 s : vitesse x 1,6 ; ils traversent la mêlée sans "
                          "s'arrêter jusqu'au plus gros groupe de marqués (à moins de 500 px).",
                          cooldown=30, duration=5, speed=1.6, rule="elfes"),),
    "treewarden": (TroopAbility("sap", "Sève", "5 s : les soldats alliés à moins de 250 px regagnent 6 % de leurs PV "
                                "par seconde.",
                                cooldown=35, duration=5, rule="elfes"),),
    # Armée moderne (15/12/2026) : premiers jets, tous des effets temporaires sur le régiment
    "pistol": (TroopAbility("run_and_gun", "Tir en mouvement", "6 s : dégâts x1,5.",
                            cooldown=30, duration=6, atk=1.5),),
    # Escouades modernes (23/12/2026) : règle dans content/factions/moderne.py ; presque toutes coûtent des munitions
    "rifleman": (TroopAbility("frag", "Grenades", "Cliquez où les lancer (300 px au plus) : 180 dégâts à tout ce qui "
                              "est dans la zone de 90 px (escouade au complet). Coûte 15 munitions.",
                              cooldown=25, range=300, radius=90, ammo=15, rule="moderne"),),
    "smg": (TroopAbility("sweep", "Nettoyage", "4 s : dégâts x 2, vitesse x 1,3. Coûte 20 munitions.",
                         cooldown=25, duration=4, atk=2.0, speed=1.3, ammo=20, rule="moderne"),),
    "hmg": (TroopAbility("suppress", "Tir de barrage", "5 s, à l'arrêt : les monstres devant l'escouade (240 px) "
                         "avancent et frappent deux fois moins vite. Coûte 25 munitions.",
                         cooldown=30, duration=5, ammo=25, rule="moderne"),),
    "sniper": (TroopAbility("headshot", "Cible prioritaire", "À l'arrêt : un tir chacun, dégâts x 3, sur les monstres "
                            "qui ont le plus de PV à portée. Coûte 20 munitions.",
                            cooldown=30, ammo=20, rule="moderne"),),
    "mortar": (TroopAbility("shelling", "Pilonnage", "Mortiers en place, cliquez où tirer (de 250 à 560 px) : 8 obus "
                            "en 4 s (2 par mortier), 130 dégâts dans 60 px chacun. Coûte 30 munitions.",
                            cooldown=40, range=560, radius=110, ammo=30, rule="moderne"),),
    "tank": (TroopAbility("breakthrough", "Percée", "Les chars foncent tout droit sur 250 px : ils écrasent les petits "
                          "monstres, blessent et repoussent les autres. Ne coûte pas de munitions.",
                          cooldown=30, rule="moderne"),),
    # Horde orque (23/12/2026, docs/FICHES_FACTIONS.md § 6) : autour de la FUREUR (content/factions/orcs.py)
    "grunt": (TroopAbility("war_cry", "Cri de guerre", "+ 25 de fureur à tous les régiments orques à moins "
                           "de 200 px (brutes comprises), alliés compris.",
                           cooldown=40, rule="orcs", radius=200),),
    "wolf": (TroopAbility("howl", "Hurlement", "5 s : vitesse x 1,5. Leur fureur ne baisse pas "
                          "pendant 15 s.",
                          cooldown=35, duration=5, speed=1.5, rule="orcs"),),
    "javelin": (TroopAbility("javelin_volley", "Volée de javelots", "4 s : dégâts x2.",
                             cooldown=30, duration=4, atk=2.0),),
    "ogre": (TroopAbility("smash", "Fracas", "Blesse et repousse les monstres devant la ligne, de x 1 (à "
                          "froid) à x 3 (déchaînés). La fureur n'est pas dépensée.",
                          cooldown=30, zone=90, damage=70, knock=35, rule="orcs"),),
    "drummer": (TroopAbility("drumroll", "Roulement", "6 s : la fureur des régiments orques à moins de 300 px "
                             "monte deux fois plus vite.",
                             cooldown=35, duration=6, rule="orcs", radius=300),),
    "warshaman": (TroopAbility("bloodletting", "Saignée", "Cliquez un régiment orque, à moins de 320 px : il perd "
                               "15 % de ses PV (sans en mourir) et gagne un cran de fureur.",
                               cooldown=30, range=320, rule="orcs"),),
    # Morts-vivants, Empire, Steppes (15/12/2026) : premiers jets
    # (morts-vivants : content/factions/undead.py, 23/12/2026 ; ils dépensent les cadavres du champ de bataille)
    "skeleton": (TroopAbility("sacrifice", "Sacrifice", "10 squelettes des derniers rangs tombent en poussière d'os : "
                              "10 cadavres de plus à dépenser, sans perte de moral.",
                              cooldown=30, rule="undead"),),
    "bonespear": (TroopAbility("bone_wall", "Mur d'os", "Dépense 10 cadavres à moins de 250 px : cliquez où dresser un "
                               "mur de 160 px qui arrête les monstres au sol pendant 45 s.",
                               cooldown=30, wall=5, range=260, rule="undead"),),
    "ghoul": (TroopAbility("feast", "Festin", "Chaque goule dévore un cadavre à moins de 250 px : + 40 % de ses PV, "
                           "puis 6 s de dégâts x 1,6 (moins s'il n'y en a pas pour toutes).",
                           cooldown=30, duration=6, atk=1.6, rule="undead"),),
    "revenant": (TroopAbility("bone_armor", "Armure d'os", "Dépense 8 cadavres à moins de 250 px : pendant 12 s, le "
                              "régiment ne sent pas les 2 000 premiers dégâts.",
                              cooldown=40, duration=12, rule="undead"),),
    "bonearcher": (TroopAbility("bone_hail", "Grêle d'os", "4 s : dégâts x2.",
                                cooldown=30, duration=4, atk=2.0),),
    "necromancer": (TroopAbility("corpse_blast", "Explosion de cadavres", "Cliquez une zone : tous ses cadavres "
                                 "explosent, chacun blesse de 70 les monstres à moins de 50 px (5 explosions au plus "
                                 "par monstre).",
                                 cooldown=20, range=300, radius=150, rule="undead"),),
    # (la tortue des légionnaires est devenue une FORMATION le 17/12 : content/formations.py)
    "legionary": (TroopAbility("pila", "Volée de pilums", "Un jet devant le premier rang : blesse tous les monstres à "
                               "moins de 130 px.", cooldown=30, zone=130, damage=70, rule="empire"),),
    "auxiliary": (TroopAbility("auxiliary_volley", "Volée", "5 s : dégâts x2.",
                               cooldown=30, duration=5, atk=2.0),),
    "ballista": (TroopAbility("piercing", "Trait perforant", "Cliquez la direction : un trait qui traverse tout sur "
                              "380 px (500 dégâts à chaque monstre, batterie complète).",
                              cooldown=30, range=380, line=26, damage=500, rule="empire"),),
    # Propagande et répression (23/12/2026) : tension et risques dans content/factions/empire.py
    "commissar": (TroopAbility("repression", "Répression", "Cliquez un de vos régiments (à 300 px au plus) : il perd "
                               "10 % de ses hommes, son moral remonte au maximum et il ne peut plus se débander "
                               "pendant 10 s. Tension + 30. S'il allait se révolter : révolte écrasée, au prix "
                               "de 20 % des hommes.",
                               cooldown=25, range=300, ally=True, rule="empire"),),
    "crier": (TroopAbility("discourse", "Discours", "8 s, tous vos régiments à 250 px : dégâts x 1,4, vitesse x 1,15, "
                           "+ 15 de moral. Tension + 20 chacun, avec le risque de révolte affiché au-dessus d'eux.",
                           cooldown=25, radius=250, rule="empire"),),
    "cataphract": (TroopAbility("iron_charge", "Charge d'acier", "5 s : vitesse x1,5, dégâts x1,5.",
                                cooldown=35, duration=5, atk=1.5, speed=1.5),),
    "praetorian": (TroopAbility("guard_stance", "Garde rapprochée", "8 s : dégâts reçus x0,5, dégâts x1,3.",
                                cooldown=40, duration=8, atk=1.3, taken=0.5),),
    # Steppes (23/12/2026) : `rule="steppes"` = exécutée par content/factions/steppes.py
    "hunter": (TroopAbility("barbed", "Flèches barbelées", "6 s : les monstres touchés vont deux fois moins vite "
                            "(marche et coups).",
                            cooldown=30, duration=6),),
    "horsearcher": (TroopAbility("shoot_and_scoot", "Tir et fuite", "5 s : vitesse x 1,5, tir x 1,4.",
                                 cooldown=30, duration=5, atk=1.4, speed=1.5),),
    "lightlancer": (TroopAbility("feint", "Fuite feinte", "Les monstres à moins de 250 px les prennent pour cible "
                                 "pendant 10 s : menez-les où vous voulez. Bloqué par une ligne, un monstre renonce.",
                                 cooldown=35, rule="steppes"),),
    "kheshig": (TroopAbility("khan_charge", "Charge du khan", "Dépense l'élan : la charge qui touche dans les 5 s "
                             "frappe de x 1 (élan vide) à x 3 (élan plein). Déjà au contact, elle part aussitôt.",
                             cooldown=30, rule="steppes"),),
    "windshaman": (TroopAbility("gale", "Bourrasque", "Repousse de 120 px tous les monstres à moins de 200 px "
                                "(sauf les boss).",
                                cooldown=30, zone=200, knock=120),),
    "lasso": (TroopAbility("lasso", "Lasso", "Immobilise 4 s le plus gros monstre à portée (un boss : deux fois plus "
                           "lent).",
                           cooldown=20, rule="steppes"),),
}


def validate(table: dict[str, tuple[TroopAbility, ...]] = TROOP_ABILITIES) -> list[str]:
    errors = []
    for kind, abilities in table.items():
        if not 1 <= len(abilities) <= 4:
            errors.append(f"{kind} : 1 à 4 compétences")
        if len({a.id for a in abilities}) != len(abilities):
            errors.append(f"{kind} : identifiants en double")
        for a in abilities:
            if a.cooldown <= 0 or a.duration < 0 or min(a.atk, a.taken, a.speed) <= 0 or a.morale < 0:
                errors.append(f"{a.id} : valeurs invalides")
            if min(a.zone, a.cone, a.damage, a.knock, a.salvo, a.wall, a.range, a.line, a.slow_time, a.ammo) < 0 \
                    or a.slow <= 0:
                errors.append(f"{a.id} : effet instantané invalide")
            if (a.wall and not a.range) or (a.range and not (a.wall or a.rule)) \
                    or (a.damage and not (a.zone or a.cone or a.line)):
                errors.append(f"{a.id} : portée ou zone manquante")
            if a.duration == 0 and a.morale == 0 and not a.instant:
                errors.append(f"{a.id} : aucun effet")
            if a.duration > a.cooldown:
                errors.append(f"{a.id} : l'effet dure plus que la recharge")
    return errors
