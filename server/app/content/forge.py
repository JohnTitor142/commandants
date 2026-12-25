"""La FORGE du mode « Continuer » (25/12/2026, docs/FICHE_CONTINUER.md § 3) : cinq améliorations SANS dernier rang.

Ouverte dès que l'équipe continue après la victoire. Chaque commandant achète ses rangs, pour lui seul ; l'effet est
immédiat et dure toute la partie. Un rang vaut un peu plus qu'une vague de montée des monstres (content/endless.py) :
« Armes » et « Armures » au rang n = de quoi affronter la vague 20 + n. Le prix monte à chaque rang : c'est lui qui
finit par arrêter la partie, pas un plafond.

`UPGRADES` : données pures. `Forge` = `World.forge` : rangs d'une partie, multiplicateurs lus par sim.py.
Valeurs = premiers jets, réglées par des mesures entre IA."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ATK, TAKEN = 1.05, 0.97                    # par rang, cumulés
MORALE, HEAL = 0.95, 1.05
TOWER, BLD = 1.07, 0.94
GOLD = 0.06                                # par rang, ajouté (cumulé, l'or s'emballerait)
RECRUIT, RECRUIT_MIN = 0.95, 0.2
MAX_BUY = 100                              # rangs par clic, au plus


@dataclass(frozen=True)
class Upgrade:
    id: str
    name: str
    desc: str
    cost: float                            # prix du premier rang
    grow: float                            # x prix à chaque rang
    weight: float                          # IA : rangs voulus pour un rang d'Armes


UPGRADES = (
    Upgrade("arms", "Armes", "Dégâts de vos troupes, de votre héros, des sorts et des compétences.", 900.0, 1.03, 1.0),
    Upgrade("armor", "Armures", "Dégâts reçus par vos troupes et votre héros.", 900.0, 1.03, 1.0),
    Upgrade("discipline", "Discipline", "Moral perdu par vos régiments, soins reçus.", 500.0, 1.03, 0.4),
    Upgrade("works", "Fortifications", "Dégâts de vos tours, dégâts reçus par vos murs et bâtiments.", 500.0, 1.03,
            0.3),
    Upgrade("supply", "Intendance", "Or rapporté par vos ouvriers, temps de sortie des régiments.", 500.0, 1.03, 0.3),
)
INDEX = {u.id: i for i, u in enumerate(UPGRADES)}
ARMS, ARMOR, DISCIPLINE, WORKS, SUPPLY = range(5)


def price(i: int, rank: int, n: int = 1) -> int:
    """Or pour passer cette amélioration du rang `rank` au rang `rank + n`."""
    u = UPGRADES[i]
    return sum(round(u.cost * u.grow ** (rank + k)) for k in range(n))


def effects(i: int, rank: int) -> list[float]:
    """Les deux multiplicateurs de cette amélioration à ce rang (un seul pour Armes et Armures)."""
    return [[ATK ** rank], [TAKEN ** rank], [MORALE ** rank, HEAL ** rank], [TOWER ** rank, BLD ** rank],
            [1.0 + GOLD * rank, max(RECRUIT_MIN, RECRUIT ** rank)]][i]


def info() -> list[dict]:
    return [{"id": u.id, "name": u.name, "desc": u.desc} for u in UPGRADES]


class Forge:
    def __init__(self, w) -> None:
        self.w = w
        self.rank = np.zeros((len(w.gold), len(UPGRADES)), dtype=np.int64)
        self.refresh()

    def refresh(self) -> None:
        """Multiplicateurs par commandant, refaits après un achat."""
        r = self.rank
        self.any = bool(r.any())
        self.atk = ATK ** r[:, ARMS]
        self.taken = TAKEN ** r[:, ARMOR]
        self.morale, self.heal = MORALE ** r[:, DISCIPLINE], HEAL ** r[:, DISCIPLINE]
        self.reg_time = np.maximum(RECRUIT_MIN, RECRUIT ** r[:, SUPPLY])

    def tables(self) -> None:
        """Complète les tables des recherches (World._research_tables) : tours, bâtiments, or des ouvriers."""
        w, r = self.w, self.rank
        w.res_tower *= TOWER ** r[:, WORKS]
        w.res_bld *= BLD ** r[:, WORKS]
        w.res_mine *= 1.0 + GOLD * r[:, SUPPLY]

    def state(self, owner: int) -> list | None:
        """Pour ce joueur (`me.forge`), une ligne par amélioration : [rang, prix d'un rang, prix de cinq, effets
        actuels, effets au rang suivant] ; None tant que la partie n'est pas continuée."""
        if not self.w.endless:
            return None
        return [[int(k), price(i, int(k)), price(i, int(k), 5), [round(e, 4) for e in effects(i, int(k))],
                 [round(e, 4) for e in effects(i, int(k) + 1)]] for i, k in enumerate(self.rank[owner])]

    def force(self, owner: np.ndarray | int) -> np.ndarray | float:
        """x dégâts d'un sort ou d'une compétence de ce commandant (1 si personne : -1)."""
        return np.where(np.asarray(owner) >= 0, self.atk[owner], 1.0) if self.any else 1.0

    def share(self, units: np.ndarray) -> np.ndarray | float:
        """Compense les Armures pour un coup compté en PART des PV max (attaques annoncées) : il garde sa part, sinon
        ces attaques ne feraient plus peur."""
        w = self.w
        return 1.0 / self.taken[w.reg_owner[w.reg[units]]] if self.any else 1.0

    def buy(self, owner: int, what: str, n: int = 1) -> bool:
        """Achète `n` rangs, ou autant que l'or le permet (au moins un)."""
        w, i = self.w, INDEX.get(what, -1)
        if i < 0 or not w.endless or not w.fighting():
            return False
        rank = int(self.rank[owner, i])
        n = min(max(1, n), MAX_BUY)
        while n > 1 and price(i, rank, n) > w.gold[owner]:
            n -= 1
        cost = price(i, rank, n)
        if w.gold[owner] < cost:
            w.notify(owner, f"Forge : il faut {cost} or.")
            return False
        w.gold[owner] -= cost
        self.rank[owner, i] += n
        self.refresh()
        w._research_tables()
        return True

    def ai(self, owner: int, keep: float) -> None:
        """IA : un rang à la fois, le plus en retard sur l'équilibre voulu, en gardant `keep` or pour ses régiments."""
        i = min(range(len(UPGRADES)), key=lambda k: ((self.rank[owner, k] + 1) / UPGRADES[k].weight, k))
        if self.w.gold[owner] >= keep + price(i, int(self.rank[owner, i])):
            self.buy(owner, UPGRADES[i].id)
