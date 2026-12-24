"""Base des RÈGLES DE FACTION (23/12/2026) : ce qu'une faction a d'unique, dans son propre fichier, au lieu de grossir
sim.py. Même idée que `HeroMechanic` pour les héros (content/mechanics.py).

Un objet par règle et par partie (`World.rules[id]`, recréé à chaque partie) : il garde l'état propre à la règle et la
simulation appelle ses crochets. Toutes les règles tournent toujours : à chacune de ne toucher que SES types d'unités,
et de rendre la main tout de suite s'il n'y en a pas. Boucler sur les régiments est permis (64 au plus), jamais sur les
unités.

Pour changer la force d'un régiment, `update` MULTIPLIE les facteurs du pas (remis à 1 juste avant) :
    w.f_atk, w.f_taken, w.f_reach, w.f_morale (moral perdu), w.f_speed, w.f_fire (cadence des tireurs, 0 = muets),
    w.f_flank (moral perdu de flanc ou de dos), w.f_cool (recharge des compétences)
Un effet temporaire donné à un AUTRE régiment (discours, ordre partagé) : `w.aid_reg`. `w.reg_steady` = s pendant
lesquelles un régiment ne peut pas se débander.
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

    def start(self, owner: int, regs: range) -> None:
        """L'armée de départ d'un commandant de cette faction vient d'être posée (soldats compris) : l'arranger."""

    def update(self, dt: float) -> None:
        """Au début de chaque pas, avant le choix des cibles : faire bouger la jauge, multiplier les facteurs `f_*`."""

    def aim(self, melee: np.ndarray, ranged: np.ndarray, reach: np.ndarray, least: np.ndarray,
            s_target: np.ndarray) -> None:
        """Choix des cibles, AVANT celui des tireurs : écrire `s_target[tireur]` donne sa cible à un tireur (celui qui
        reste à -1 prend le monstre le plus proche). `reach`, `least` : portées de `ranged`.
        La mêlée a déjà choisi."""

    def ordered(self, r: int) -> None:
        """Le régiment `r` reçoit un nouvel ordre de déplacement ou d'arrêt (joueur ou IA) : oublier un ordre propre à
        la faction."""

    def aim_monsters(self, mons: np.ndarray, target: np.ndarray) -> None:
        """Les monstres `mons` ont choisi leur cible (`target` : unité de chacun, -1 = aucune) : à modifier en place."""

    def steer_monsters(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> None:
        """Direction de marche de chaque monstre (`dx`, `dy`, pas forcément unitaire) : à modifier en place."""

    def strike(self, atk: np.ndarray, target: np.ndarray, boost: np.ndarray) -> None:
        """Les soldats `atk` frappent chacun `target` à ce pas ; `boost` = multiplicateur de ses dégâts, à modifier en
        place (bonus contre certaines cibles) ; c'est aussi le moment de poser un effet sur les monstres touchés."""

    def fight(self, atk: np.ndarray, struck: np.ndarray) -> None:
        """À chaque pas, qui se bat : `atk` = soldats qui frappent (mêlée comme tir), `struck` = unités frappées par des
        monstres (avec répétitions ; ouvriers et vampires compris, `w.reg` = -1)."""

    def zone(self, dmg: np.ndarray, mag: np.ndarray, cell: np.ndarray, power: np.ndarray, mons: np.ndarray,
             m_cell: np.ndarray, rows: int) -> list[tuple] | None:
        """Après les dégâts de zone des tireurs `mag` (chacun `power` dans la case `cell` de sa cible ; `m_cell` = case
        de chaque monstre ; case = colonne * rows + ligne) : corriger `dmg`. Des monstres touchés EN PLUS se déclarent en renvoyant leurs parts pour le tableau des
        scores : [(monstres, commandants, types, dégâts)]."""

    def shots(self, men: np.ndarray, target: np.ndarray) -> None:
        """Ces soldats viennent de lâcher un tir VISIBLE, chacun sur sa cible."""

    def aim_burst(self, s_target: np.ndarray, mons: np.ndarray, high: np.ndarray | None) -> None:
        """Choisir la cible (`s_target[unité]`, -1 = aucune) de ses tireurs par COUPS (`UnitDef.burst`), que la
        recherche commune ignore. `high` = masque des unités sur un plateau (None : carte plate)."""

    def burst(self, units: np.ndarray, targets: np.ndarray, power: np.ndarray) -> np.ndarray:
        """Ces tireurs par coups viennent de tirer. Renvoie les dégâts à infliger tout de suite à leur cible : `power`
        (dégâts du coup, tous multiplicateurs compris), ou 0 pour un obus qui tombera plus tard."""
        return power

    def fire_step(self, s_target: np.ndarray, fire: np.ndarray | None, dt: float) -> None:
        """Les cibles du pas sont connues, les dégâts pas encore appliqués : coups retardés (`w.hit_units`, comptés
        comme ceux d'une tour), munitions… `fire` = cadence de chaque unité (None : tous à pleine cadence)."""

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        """Des unités viennent de mourir. `atk` = soldats qui frappaient, `s_target[atk]` = leur cible, `dead` = masque
        des unités mortes à ce pas (monstres et soldats ; positions encore lisibles)."""

    def hurt(self, loss: np.ndarray) -> None:
        """PV que chaque unité va perdre à ce pas (armures comprises), juste avant qu'ils soient retirés : un bouclier
        de régiment les diminue EN PLACE."""

    def ability(self, r: int, a: TroopAbility, x: float | None, y: float | None) -> dict | str:
        """Compétence `a` (dont `rule` = cette règle) lancée par le régiment `r`, au point visé si `a.range`. Renvoie ce
        que le client doit dessiner (ajouté au message `fx`), ou la raison du refus (rien n'est alors dépensé)."""
        return "sans effet"

    def cast(self, r: int, a: TroopAbility) -> None:
        """Le régiment `r` vient de lancer sa compétence `a` (de n'importe quelle faction)."""

    def ai_kind(self, owner: int, post: tuple, kind: int, options: list[int]) -> int:
        """IA : type à recruter pour ce poste vacant (x, y, orientation, largeur, type, rang). `kind` = celui prévu,
        `options` = types débloqués de même catégorie (`kind` compris)."""
        return kind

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
