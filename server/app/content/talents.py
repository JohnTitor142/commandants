"""Arbres de talents des héros (étape H5) : données et validation. Module pur, testé par tests/test_talents.py.

Un arbre = une liste de `TalentNode`, rangés en BRANCHES (colonnes à l'écran). Le héros gagne 1 point par niveau
(20 au niveau 21) ; un point achète un RANG d'un talent si :
- le héros a le niveau requis (`min_level` : les talents forts arrivent tard) ;
- chaque prérequis (`requires`) a au moins un rang ;
- le talent n'est pas à son rang maximal (`ranks`).
Il y a plus de rangs que de points (36 pour 20) : il faut CHOISIR.

Effets, appliqués une fois par rang (Hero.learn) :
- `StatBonus(stat, flat, mult)` : bonus fixe et / ou pourcentage (`mult` = 0,08 pour +8 %) sur une statistique ;
  passe par le résolveur de stats.py (modificateur de source « talent:<id> ») ;
- `SpellBonus(spell, …)` : modifie un sort du héros (dégâts, zone, recharge, coût, portée, moral et soin du cri).
Ajouter une sorte d'effet : une classe ici, son application dans hero.py, sa vérification dans `validate`.
"""
from __future__ import annotations

from dataclasses import dataclass

from .stats import Stat


@dataclass(frozen=True)
class StatBonus:
    stat: Stat
    flat: float = 0.0
    mult: float = 0.0          # +8 % par rang : 0.08


@dataclass(frozen=True)
class SpellBonus:
    spell: str                 # identifiant du sort (content/spells.py)
    damage: float = 0.0        # ajouté à chaque brique de dégâts
    radius: float = 0.0        # px
    cooldown: float = 0.0      # s (négatif = plus court)
    mana: float = 0.0          # coût (négatif = moins cher)
    range: float = 0.0         # px (sorts ciblés)
    morale: float = 0.0        # cri de ralliement : moral rendu
    heal: float = 0.0          # cri de ralliement : part des PV rendue


TalentEffect = StatBonus | SpellBonus


@dataclass(frozen=True)
class TalentNode:
    id: str
    name: str
    desc: str                  # ce que donne UN rang
    branch: str                # colonne à l'écran
    min_level: int             # niveau du héros requis
    effects: tuple[TalentEffect, ...]
    ranks: int = 1
    requires: tuple[str, ...] = ()

    def info(self) -> dict:
        """Pour le client (arbre dessiné par client/src/talents.js)."""
        return {"id": self.id, "name": self.name, "desc": self.desc, "branch": self.branch,
                "min_level": self.min_level, "ranks": self.ranks, "requires": list(self.requires)}


G, C, A = "Guerrier", "Chef", "Arcanes"

# Arbre du héros « socle » : 3 branches, paliers aux niveaux 2, 5, 9, 13 et 17 ; dernier palier = talent ultime.
SOCLE_TALENTS: tuple[TalentNode, ...] = (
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
SOCLE_AI_ORDER: tuple[str, ...] = (
    "cuir", "force", "endurance", "cuir", "force", "voix", "tourbillon", "vigueur", "source", "soins",
    "foudre", "vigueur", "lames", "orage", "voix", "tourbillon", "colosse", "banniere", "force", "cuir",
    "reserve", "endurance", "soins", "foudre", "concentration", "colere",
)


def validate(nodes: tuple[TalentNode, ...], spell_ids: set[str], ai_order: tuple[str, ...] = ()) -> list[str]:
    """Erreurs de données d'un arbre (liste vide si tout va bien). Les prérequis doivent être DÉCLARÉS AVANT le talent
    qui les demande (pas de cycle possible) et ne pas demander un niveau plus haut que lui."""
    errors = []
    seen: dict[str, TalentNode] = {}
    for n in nodes:
        if n.id in seen:
            errors.append(f"{n.id} : identifiant en double")
        if not n.id.replace("_", "").isalnum() or not n.id.isascii() or n.id != n.id.lower() or len(n.id) > 32:
            errors.append(f"{n.id} : identifiant invalide (minuscules, chiffres, _)")
        if not 1 <= n.min_level <= 21 or n.ranks < 1 or not n.effects:
            errors.append(f"{n.id} : niveau, rangs ou effets invalides")
        for r in n.requires:
            if r not in seen:
                errors.append(f"{n.id} : prérequis {r!r} inconnu ou déclaré après")
            elif seen[r].min_level > n.min_level:
                errors.append(f"{n.id} : prérequis {r!r} demande un niveau plus haut")
        for e in n.effects:
            if isinstance(e, SpellBonus) and e.spell not in spell_ids:
                errors.append(f"{n.id} : sort {e.spell!r} inconnu")
            if isinstance(e, StatBonus) and not (e.flat or e.mult):
                errors.append(f"{n.id} : bonus de statistique nul")
        seen[n.id] = n
    for i in ai_order:
        if i not in seen:
            errors.append(f"ordre de l'IA : talent {i!r} inconnu")
    return errors
