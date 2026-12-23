"""Base des RÈGLES DE FACTION (23/12/2026) : ce qu'une faction a d'unique, dans son propre fichier, au lieu de grossir
sim.py. Même idée que `HeroMechanic` pour les héros (content/mechanics.py).

Un objet par règle et par partie (`World.rules[id]`, recréé à chaque partie) : il garde l'état propre à la règle et la
simulation appelle ses crochets. Toutes les règles tournent toujours : à chacune de ne toucher que SES types d'unités,
et de rendre la main tout de suite s'il n'y en a pas. Boucler sur les régiments est permis (64 au plus), jamais sur les
unités.

Pour changer la force d'un régiment, `update` MULTIPLIE les facteurs du pas (remis à 1 juste avant) :
    w.f_atk, w.f_taken, w.f_reach, w.f_morale (moral perdu), w.f_speed, w.f_fire (cadence des tireurs, 0 = muets)
La jauge du régiment est `w.reg_gauge` ; ses crans (`w.reg_cran`) et leurs multiplicateurs sont dans content/gauges.py.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ...sim import World
    from ..abilities import TroopAbility


class FactionRules:
    id = ""

    def __init__(self, world: World):
        """État de la règle. Les tableaux par régiment du monde existent déjà ; aucun régiment n'est encore créé."""
        self.w = world

    def new_regiment(self, r: int) -> None:
        """Un régiment vient d'occuper la place `r` (numéros réutilisés : remettre son état à zéro)."""

    def update(self, dt: float) -> None:
        """Au début de chaque pas, avant le choix des cibles : faire bouger la jauge, multiplier les facteurs `f_*`."""

    def aim(self, melee: np.ndarray, ranged: np.ndarray, reach: np.ndarray, least: np.ndarray,
            s_target: np.ndarray) -> None:
        """Choix des cibles, AVANT celui des tireurs : écrire `s_target[tireur]` donne sa cible à un tireur (celui qui
        reste à -1 prend le monstre le plus proche). `reach`, `least` : portées de `ranged`.
        La mêlée a déjà choisi."""

    def blows(self, atk: np.ndarray, target: np.ndarray) -> np.ndarray | None:
        """Multiplicateur des dégâts de chaque soldat `atk` contre SA cible (None = x 1 pour tous)."""
        return None

    def zone(self, dmg: np.ndarray, mag: np.ndarray, cell: np.ndarray, power: np.ndarray, mons: np.ndarray,
             m_cell: np.ndarray, rows: int) -> None:
        """Après les dégâts de zone des tireurs `mag` (chacun `power` dans la case `cell` de sa cible ; `m_cell` = case
        de chaque monstre ; case = colonne * rows + ligne) : corriger `dmg`."""

    def shots(self, men: np.ndarray, target: np.ndarray) -> None:
        """Ces soldats viennent de lâcher un tir VISIBLE, chacun sur sa cible."""

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        """Des unités viennent de mourir. `atk` = soldats qui frappaient, `s_target[atk]` = leur cible, `dead` = masque
        des unités mortes à ce pas (monstres et soldats ; positions encore lisibles)."""

    def ability(self, r: int, a: TroopAbility, x: float | None, y: float | None) -> dict | str:
        """Compétence `a` (dont `rule` = cette règle) lancée par le régiment `r`, au point visé si `a.range`. Renvoie ce
        que le client doit dessiner (ajouté au message `fx`), ou la raison du refus (rien n'est alors dépensé)."""
        return "sans effet"

    def ai_aim(self, r: int, a: TroopAbility) -> bool | tuple[float, float] | None:
        """IA : lancer `a` maintenant ? None = règle commune (assez de monstres proches) ; False = non ; True = oui ;
        (x, y) = oui, à ce point."""
        return None

    def ai(self, mask: np.ndarray) -> None:
        """IA, tous les AI_EVERY pas ; `mask` = régiments en ligne des commandants sans joueur."""

    def state(self) -> dict:
        """État public, ajouté au message `game` (toutes les 0,5 s)."""
        return {}

    def info(self) -> dict:
        """Constantes utiles au client, ajoutées au message `hello`."""
        return {}
