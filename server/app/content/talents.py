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
