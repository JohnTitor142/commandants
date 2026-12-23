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
    # Elfes et armée moderne (15/12/2026) : premiers jets, tous des effets temporaires sur le régiment (les actifs à
    # mécanique nouvelle, comme un tir ciblé ou une zone au sol, viendront avec la description de l'utilisateur)
    "sentinel": (TroopAbility("precision", "Tir de précision", "5 s : dégâts x3.",
                              cooldown=35, duration=5, atk=3.0),),
    "blade": (TroopAbility("blade_dance", "Danse des lames", "6 s : vitesse x1,5, dégâts x1,4.",
                           cooldown=35, duration=6, atk=1.4, speed=1.5),),
    "watcher": (TroopAbility("rain", "Pluie de flèches", "5 s : cadence de tir doublée.",
                             cooldown=30, duration=5, atk=2.0),),
    "arcanist": (TroopAbility("nova", "Nova", "5 s : dégâts x2,5.",
                              cooldown=45, duration=5, atk=2.5),),
    "stag": (TroopAbility("ghost_charge", "Charge fantôme", "5 s : vitesse x1,6, dégâts x1,5.",
                          cooldown=35, duration=5, atk=1.5, speed=1.6),),
    "pistol": (TroopAbility("run_and_gun", "Tir en mouvement", "6 s : dégâts x1,5.",
                            cooldown=30, duration=6, atk=1.5),),
    "smg": (TroopAbility("burst", "Rafale", "4 s : dégâts x2.",
                         cooldown=30, duration=4, atk=2.0),),
    "hmg": (TroopAbility("emplace", "Mise en batterie", "10 s : dégâts x2,5, mais vitesse x0,1.",
                         cooldown=45, duration=10, atk=2.5, speed=0.1),),
    "grenadier": (TroopAbility("barrage", "Barrage", "5 s : dégâts x2.",
                               cooldown=35, duration=5, atk=2.0),),
    "tank": (TroopAbility("armor", "Blindage renforcé", "8 s : dégâts reçus x0,4.",
                          cooldown=40, duration=8, taken=0.4),),
    # Horde orque (15/12/2026) : premiers jets (la rage, moral gagné à chaque monstre tué, est dans sim.py)
    "grunt": (TroopAbility("war_cry", "Cri de guerre", "6 s : dégâts x1,4 ; rend 20 de moral.",
                           cooldown=40, duration=6, atk=1.4, morale=20),),
    "wolf": (TroopAbility("howl", "Hurlement", "5 s : vitesse x1,5, dégâts x1,4.",
                          cooldown=35, duration=5, atk=1.4, speed=1.5),),
    "javelin": (TroopAbility("javelin_volley", "Volée de javelots", "4 s : dégâts x2.",
                             cooldown=30, duration=4, atk=2.0),),
    "ogre": (TroopAbility("smash", "Fracas", "6 s : dégâts x1,8, dégâts reçus x0,7.",
                          cooldown=40, duration=6, atk=1.8, taken=0.7),),
    "warshaman": (TroopAbility("spirit_fury", "Fureur des esprits", "5 s : dégâts x2 ; rend 10 de moral.",
                               cooldown=40, duration=5, atk=2.0, morale=10),),
    # Morts-vivants, Empire, Steppes (15/12/2026) : premiers jets
    "skeleton": (TroopAbility("bone_tide", "Marée d'os", "5 s : vitesse x1,3, dégâts x1,5.",
                              cooldown=35, duration=5, atk=1.5, speed=1.3),),
    "bonespear": (TroopAbility("bristle", "Hérissement", "6 s : dégâts x1,7.",
                               cooldown=35, duration=6, atk=1.7),),
    "ghoul": (TroopAbility("frenzy", "Frénésie", "6 s : dégâts x1,8, vitesse x1,3, dégâts reçus x1,2.",
                           cooldown=40, duration=6, atk=1.8, taken=1.2, speed=1.3),),
    "revenant": (TroopAbility("iron_will", "Volonté de fer", "8 s : dégâts reçus x0,4, vitesse x0,7.",
                              cooldown=40, duration=8, taken=0.4, speed=0.7),),
    "bonearcher": (TroopAbility("bone_hail", "Grêle d'os", "4 s : dégâts x2.",
                                cooldown=30, duration=4, atk=2.0),),
    "necromancer": (TroopAbility("plague", "Épidémie", "5 s : dégâts x2,3.",
                                 cooldown=45, duration=5, atk=2.3),),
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
    "hunter": (TroopAbility("hunt", "Chasse", "5 s : dégâts x1,8.",
                            cooldown=30, duration=5, atk=1.8),),
    "horsearcher": (TroopAbility("shoot_and_scoot", "Tir et fuite", "5 s : vitesse x1,5, dégâts x1,4.",
                                 cooldown=30, duration=5, atk=1.4, speed=1.5),),
    "lightlancer": (TroopAbility("raid", "Razzia", "5 s : vitesse x1,5, dégâts x1,4.",
                                 cooldown=35, duration=5, atk=1.4, speed=1.5),),
    "kheshig": (TroopAbility("khan_charge", "Charge du khan", "5 s : vitesse x1,5, dégâts x1,5.",
                             cooldown=35, duration=5, atk=1.5, speed=1.5),),
    "windshaman": (TroopAbility("gale", "Bourrasque", "5 s : dégâts x2,3.",
                                cooldown=45, duration=5, atk=2.3),),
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
            if min(a.zone, a.cone, a.damage, a.knock, a.salvo, a.wall, a.range, a.line, a.slow_time) < 0 or a.slow <= 0:
                errors.append(f"{a.id} : effet instantané invalide")
            if (bool(a.wall) != (a.range > 0) and not a.rule) or (a.damage and not (a.zone or a.cone or a.line)):
                errors.append(f"{a.id} : portée ou zone manquante")
            if a.duration == 0 and a.morale == 0 and not a.instant:
                errors.append(f"{a.id} : aucun effet")
            if a.duration > a.cooldown:
                errors.append(f"{a.id} : l'effet dure plus que la recharge")
    return errors
