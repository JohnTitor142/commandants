"""Compétences de TROUPE (étape H6, 2e moitié) : données. Chaque type d'unité en déclare jusqu'à 4, sur les touches
physiques Z X C V du sous-groupe actif. Toutes sont des EFFETS TEMPORAIRES sur le régiment (multiplicateurs d'attaque,
de dégâts reçus et de vitesse, pendant `duration` secondes) ou instantanés (`morale`), avec un temps de recharge.

Case 1 (Z) : la compétence propre au type ; case 2 (X) : « Serrez les rangs », commune à toutes les troupes.
Un régiment ne porte qu'un effet temporaire à la fois. Un régiment MIXTE n'a que « Serrez les rangs ».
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


CLOSE_RANKS = TroopAbility("close_ranks", "Serrez les rangs", "Rend 30 de moral au régiment tout de suite.",
                           cooldown=45, morale=30)

TROOP_ABILITIES: dict[str, tuple[TroopAbility, ...]] = {
    "sword": (TroopAbility("bulwark", "Rempart", "8 s : le régiment reçoit moitié moins de dégâts.",
                           cooldown=40, duration=8, taken=0.5), CLOSE_RANKS),
    "spear": (TroopAbility("pikes", "Piques en avant", "6 s : dégâts x 1,6.",
                           cooldown=35, duration=6, atk=1.6), CLOSE_RANKS),
    "archer": (TroopAbility("volley", "Salve rapide", "5 s : cadence de tir doublée.",
                            cooldown=30, duration=5, atk=2.0), CLOSE_RANKS),
    "mage": (TroopAbility("overload", "Surcharge arcanique", "5 s : dégâts x 2,5.",
                          cooldown=45, duration=5, atk=2.5), CLOSE_RANKS),
    "knight": (TroopAbility("gallop", "Galop", "5 s : vitesse x 1,6.",
                            cooldown=30, duration=5, speed=1.6), CLOSE_RANKS),
    "warden": (TroopAbility("shield_wall", "Mur de boucliers", "10 s : dégâts reçus x 0,35, mais vitesse x 0,5.",
                            cooldown=40, duration=10, taken=0.35, speed=0.5), CLOSE_RANKS),
    "axe": (TroopAbility("fury", "Fureur", "8 s : dégâts x 1,6, mais dégâts reçus x 1,3.",
                         cooldown=40, duration=8, atk=1.6, taken=1.3), CLOSE_RANKS),
    "gun": (TroopAbility("massed_fire", "Tir groupé", "4 s : dégâts x 2.",
                         cooldown=35, duration=4, atk=2.0), CLOSE_RANKS),
    # Elfes et armée moderne (15/12/2026) : premiers jets, tous des effets temporaires sur le régiment (les actifs à
    # mécanique nouvelle, comme un tir ciblé ou une zone au sol, viendront avec la description de l'utilisateur)
    "sentinel": (TroopAbility("precision", "Tir de précision", "5 s : dégâts x3.",
                              cooldown=35, duration=5, atk=3.0), CLOSE_RANKS),
    "blade": (TroopAbility("blade_dance", "Danse des lames", "6 s : vitesse x1,5, dégâts x1,4.",
                           cooldown=35, duration=6, atk=1.4, speed=1.5), CLOSE_RANKS),
    "watcher": (TroopAbility("rain", "Pluie de flèches", "5 s : cadence de tir doublée.",
                             cooldown=30, duration=5, atk=2.0), CLOSE_RANKS),
    "arcanist": (TroopAbility("nova", "Nova", "5 s : dégâts x2,5.",
                              cooldown=45, duration=5, atk=2.5), CLOSE_RANKS),
    "stag": (TroopAbility("ghost_charge", "Charge fantôme", "5 s : vitesse x1,6, dégâts x1,5.",
                          cooldown=35, duration=5, atk=1.5, speed=1.6), CLOSE_RANKS),
    "pistol": (TroopAbility("run_and_gun", "Tir en mouvement", "6 s : dégâts x1,5.",
                            cooldown=30, duration=6, atk=1.5), CLOSE_RANKS),
    "smg": (TroopAbility("burst", "Rafale", "4 s : dégâts x2.",
                         cooldown=30, duration=4, atk=2.0), CLOSE_RANKS),
    "hmg": (TroopAbility("emplace", "Mise en batterie", "10 s : dégâts x2,5, mais vitesse x0,1.",
                         cooldown=45, duration=10, atk=2.5, speed=0.1), CLOSE_RANKS),
    "grenadier": (TroopAbility("barrage", "Barrage", "5 s : dégâts x2.",
                               cooldown=35, duration=5, atk=2.0), CLOSE_RANKS),
    "tank": (TroopAbility("armor", "Blindage renforcé", "8 s : dégâts reçus x0,4.",
                          cooldown=40, duration=8, taken=0.4), CLOSE_RANKS),
    # Horde orque (15/12/2026) : premiers jets (la rage, moral gagné à chaque monstre tué, est dans sim.py)
    "grunt": (TroopAbility("war_cry", "Cri de guerre", "6 s : dégâts x1,4 ; rend 20 de moral.",
                           cooldown=40, duration=6, atk=1.4, morale=20), CLOSE_RANKS),
    "wolf": (TroopAbility("howl", "Hurlement", "5 s : vitesse x1,5, dégâts x1,4.",
                          cooldown=35, duration=5, atk=1.4, speed=1.5), CLOSE_RANKS),
    "javelin": (TroopAbility("javelin_volley", "Volée de javelots", "4 s : dégâts x2.",
                             cooldown=30, duration=4, atk=2.0), CLOSE_RANKS),
    "ogre": (TroopAbility("smash", "Fracas", "6 s : dégâts x1,8, dégâts reçus x0,7.",
                          cooldown=40, duration=6, atk=1.8, taken=0.7), CLOSE_RANKS),
    "warshaman": (TroopAbility("spirit_fury", "Fureur des esprits", "5 s : dégâts x2 ; rend 10 de moral.",
                               cooldown=40, duration=5, atk=2.0, morale=10), CLOSE_RANKS),
    # Morts-vivants, Empire, Steppes (15/12/2026) : premiers jets
    "skeleton": (TroopAbility("bone_tide", "Marée d'os", "5 s : vitesse x1,3, dégâts x1,5.",
                              cooldown=35, duration=5, atk=1.5, speed=1.3), CLOSE_RANKS),
    "bonespear": (TroopAbility("bristle", "Hérissement", "6 s : dégâts x1,7.",
                               cooldown=35, duration=6, atk=1.7), CLOSE_RANKS),
    "ghoul": (TroopAbility("frenzy", "Frénésie", "6 s : dégâts x1,8, vitesse x1,3, dégâts reçus x1,2.",
                           cooldown=40, duration=6, atk=1.8, taken=1.2, speed=1.3), CLOSE_RANKS),
    "revenant": (TroopAbility("iron_will", "Volonté de fer", "8 s : dégâts reçus x0,4, vitesse x0,7.",
                              cooldown=40, duration=8, taken=0.4, speed=0.7), CLOSE_RANKS),
    "necromancer": (TroopAbility("plague", "Épidémie", "5 s : dégâts x2,3.",
                                 cooldown=45, duration=5, atk=2.3), CLOSE_RANKS),
    # (la tortue des légionnaires est devenue une FORMATION le 17/12 : content/formations.py)
    "legionary": (TroopAbility("pila", "Volée de pilums", "4 s : dégâts x2.",
                               cooldown=35, duration=4, atk=2.0), CLOSE_RANKS),
    "auxiliary": (TroopAbility("auxiliary_volley", "Volée", "5 s : dégâts x2.",
                               cooldown=30, duration=5, atk=2.0), CLOSE_RANKS),
    "ballista": (TroopAbility("heavy_bolts", "Traits lourds", "6 s : dégâts x2,2.",
                              cooldown=40, duration=6, atk=2.2), CLOSE_RANKS),
    "cataphract": (TroopAbility("iron_charge", "Charge d'acier", "5 s : vitesse x1,5, dégâts x1,5.",
                                cooldown=35, duration=5, atk=1.5, speed=1.5), CLOSE_RANKS),
    "praetorian": (TroopAbility("guard_stance", "Garde rapprochée", "8 s : dégâts reçus x0,5, dégâts x1,3.",
                                cooldown=40, duration=8, atk=1.3, taken=0.5), CLOSE_RANKS),
    "hunter": (TroopAbility("hunt", "Chasse", "5 s : dégâts x1,8.",
                            cooldown=30, duration=5, atk=1.8), CLOSE_RANKS),
    "horsearcher": (TroopAbility("shoot_and_scoot", "Tir et fuite", "5 s : vitesse x1,5, dégâts x1,4.",
                                 cooldown=30, duration=5, atk=1.4, speed=1.5), CLOSE_RANKS),
    "lightlancer": (TroopAbility("raid", "Razzia", "5 s : vitesse x1,5, dégâts x1,4.",
                                 cooldown=35, duration=5, atk=1.4, speed=1.5), CLOSE_RANKS),
    "kheshig": (TroopAbility("khan_charge", "Charge du khan", "5 s : vitesse x1,5, dégâts x1,5.",
                             cooldown=35, duration=5, atk=1.5, speed=1.5), CLOSE_RANKS),
    "windshaman": (TroopAbility("gale", "Bourrasque", "5 s : dégâts x2,3.",
                                cooldown=45, duration=5, atk=2.3), CLOSE_RANKS),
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
            if a.duration == 0 and a.morale == 0:
                errors.append(f"{a.id} : aucun effet")
            if a.duration > a.cooldown:
                errors.append(f"{a.id} : l'effet dure plus que la recharge")
    return errors
