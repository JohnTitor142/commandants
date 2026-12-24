"""Héros d'ESSAI : l'ancien héros de base, sans mécanique, dont les sorts et les talents n'utilisent que les briques
génériques (Damage, Rally, Dash, délai). Le jeu ne le propose plus (le Paladin l'a remplacé) ; les tests vérifient avec
lui ces briques, l'achat des talents et les réflexes génériques des héros IA (sim._hero_ai_spells)."""
from __future__ import annotations

from app.content.heroes import HeroDef
from app.content.spells import Damage, Dash, Rally, SpellDef
from app.content.stats import Stat, Stats
from app.content.talents import SpellBonus, StatBonus, TalentNode
from app.hero import Hero

# Les 4 sorts du héros d'essai (touches physiques Q W E R, soit A Z E R en AZERTY)
CLASSIC_SPELLS: tuple[SpellDef, ...] = (
    SpellDef("whirl", "Tourbillon", "Frappe tous les monstres autour du héros.", "none",
             mana=30, cooldown=6, radius=90, effects=(Damage(70, 8),)),
    SpellDef("rally", "Cri de ralliement", "Rend du moral aux régiments alliés proches"
             " et les fait régénérer pendant 8 s.", "none",
             mana=50, cooldown=20, radius=260, effects=(Rally(morale=35, heal=0.25),)),
    SpellDef("leap", "Téléportation", "Disparaît et réapparaît au point visé, frappe à l'arrivée.", "point",
             mana=40, cooldown=12, radius=70, range=300, effects=(Dash(), Damage(50, 6))),
    SpellDef("smite", "Frappe céleste", "Après une seconde, la foudre frappe une large zone.", "point",
             mana=100, cooldown=60, radius=140, range=650, delay=1.0, level=6, effects=(Damage(320, 30),)),
)

G, C, A = "Guerrier", "Chef", "Arcanes"

# Arbre du héros d'essai : 3 branches, paliers aux niveaux 2, 5, 9, 13 et 17 ; dernier palier = talent ultime.
CLASSIC_TALENTS: tuple[TalentNode, ...] = (
    # Guerrier : le héros qui tient la ligne lui-même
    TalentNode("force", "Force", "+8 % d'attaque.", G, 2, (StatBonus(Stat.ATTACK, mult=0.08),), ranks=3),
    TalentNode("cuir", "Cuir épais", "+6 d'armure.", G, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("tourbillon", "Grand tourbillon", "Tourbillon : +20 px de zone et +20 dégâts.", G, 5,
               (SpellBonus("whirl", radius=20, damage=20),), ranks=2, requires=("force",)),
    TalentNode("vigueur", "Vigueur", "+10 % de PV max.", G, 9, (StatBonus(Stat.HP, mult=0.10),), ranks=2,
               requires=("cuir",)),
    TalentNode("lames", "Lames sanglantes", "Tourbillon : +60 dégâts et 1 s de recharge en moins.", G, 13,
               (SpellBonus("whirl", damage=60, cooldown=-1),), requires=("tourbillon",)),
    TalentNode("colosse", "Colosse", "+20 % d'attaque et +300 PV.", G, 17,
               (StatBonus(Stat.ATTACK, mult=0.20), StatBonus(Stat.HP, flat=300)), requires=("lames", "vigueur")),
    # Chef : le héros qui fait tenir ses régiments
    TalentNode("endurance", "Endurance", "+2 PV régénérés par seconde.", C, 2, (StatBonus(Stat.HP_REGEN, flat=2),),
               ranks=3),
    TalentNode("pas", "Pas rapide", "+6 % de vitesse de déplacement.", C, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode("voix", "Voix portante", "Cri de ralliement : +40 px de zone et +10 de moral.", C, 5,
               (SpellBonus("rally", radius=40, morale=10),), ranks=2),
    TalentNode("soins", "Soins de campagne", "Cri de ralliement : +10 % de PV soignés, 2 s de recharge en moins.",
               C, 9, (SpellBonus("rally", heal=0.10, cooldown=-2),), ranks=2, requires=("voix",)),
    TalentNode("elan", "Élan", "Téléportation : +80 px de portée, +30 dégâts, 2 s de recharge en moins.", C, 13,
               (SpellBonus("leap", range=80, damage=30, cooldown=-2),), ranks=2, requires=("pas",)),
    TalentNode("banniere", "Bannière immortelle", "Cri de ralliement : +30 de moral, 6 s de recharge en moins.", C,
               17, (SpellBonus("rally", morale=30, cooldown=-6),), requires=("soins",)),
    # Arcanes : le héros qui lance ses sorts plus souvent et plus fort
    TalentNode("reserve", "Réserve", "+40 de mana max.", A, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("source", "Source", "+1 mana régénéré par seconde.", A, 2, (StatBonus(Stat.MANA_REGEN, flat=1),),
               ranks=3),
    TalentNode("concentration", "Concentration", "-8 % de recharge des sorts.", A, 5,
               (StatBonus(Stat.COOLDOWN_REDUCTION, flat=0.08),), ranks=2, requires=("source",)),
    TalentNode("foudre", "Foudre élargie", "Frappe céleste : +25 px de zone et +60 dégâts.", A, 9,
               (SpellBonus("smite", radius=25, damage=60),), ranks=2),
    TalentNode("orage", "Orage", "Frappe céleste : 20 s de recharge en moins, 20 mana en moins.", A, 13,
               (SpellBonus("smite", cooldown=-20, mana=-20),), requires=("foudre",)),
    TalentNode("colere", "Colère du ciel", "Frappe céleste : +250 dégâts et +40 px de zone.", A, 17,
               (SpellBonus("smite", damage=250, radius=40),), requires=("orage", "concentration")),
)

# Ordre d'achat des héros IA (un identifiant par rang ; le premier talent achetable est pris) : un peu de tout, la
# survie d'abord (l'IA est prudente), puis les sorts qu'elle lance (tourbillon, cri, frappe ; pas le bond).
CLASSIC_AI_ORDER: tuple[str, ...] = (
    "cuir", "force", "endurance", "cuir", "force", "voix", "tourbillon", "vigueur", "source", "soins",
    "foudre", "vigueur", "lames", "orage", "voix", "tourbillon", "colosse", "banniere", "force", "cuir",
    "reserve", "endurance", "soins", "foudre", "concentration", "colere",
)

CLASSIC = HeroDef("classic", "Héros d'essai", Stats({
    Stat.HP: (900.0, 60.0),            # PV max : 900 au niveau 1, 2 100 au niveau 21
    Stat.HP_REGEN: (2.0, 0.3),         # PV/s partout (le soin près du QG s'y ajoute)
    Stat.ATTACK: (30.0, 2.5),          # dps : 30 -> 80
    Stat.ARMOR: (10.0, 1.5),           # 10 -> 40 : dégâts reçus x 0,91 -> x 0,71
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (200.0, 10.0),          # 200 -> 400
    Stat.MANA_REGEN: (3.0, 0.2),       # mana/s : 3 -> 7 (le soin près du QG rend aussi du mana)
}), CLASSIC_SPELLS, CLASSIC_TALENTS, CLASSIC_AI_ORDER,
   desc="Guerrier, chef et mage à la fois : tourbillon, cri de ralliement, bond, frappe céleste.", role="Polyvalent")


def classic(world, owner: int) -> Hero:
    """Donne ce héros au commandant (niveau 1, à neuf)."""
    world.heroes[owner] = Hero(owner, CLASSIC)
    world._apply_hero_stats(owner)
    return world.heroes[owner]
