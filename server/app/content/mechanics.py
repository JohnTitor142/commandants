"""Mécanique spéciale d'un héros (étape H6, docs/HEROES_DESIGN.md § 3) : ce qui n'existe chez aucun autre héros.

Une mécanique est un objet Python (un par héros, 4 au plus par partie : hors du chemin vectorisé de sim.py) branché par
`HeroDef.mechanic`. Elle reçoit des CROCHETS et ne touche au monde que par ses SERVICES (jamais de code spécial dans
`sim.py`) :
- `on_cast(world, owner, sp, play, level, x, y)` : un sort à brique `Play` vient d'être lancé (mana et recharge
  déjà payés ; `sp` = le sort effectif, avec ses talents ; (x, y) = point visé, ou la position du héros) ;
- `on_input(world, owner, data)`      : message client `{"t": "hero_input", "data": {...}}` (entiers seulement) ;
- `on_tick(world, owner, dt, alive)`  : chaque pas de simulation (`alive` : le héros est en vie et en ligne) ;
- `on_death(world, owner)`            : le héros vient de mourir ;
- `state_for_client()`                : dictionnaire JSON placé dans `me.hero.mech` (message privé, toutes les 0,5 s) ;
- `public_state()`                    : champs ajoutés à `game.heroes` (vus par tous) ;
- `blocks_cast()`                     : vrai tant que le héros ne peut lancer aucun sort (refusé AVANT de payer) ;
- `refuses(sp)`                       : vrai si CE sort est impossible pour l'instant (refusé AVANT de payer) ;
- `pick(world, owner, sp, x, y, reg)`  : dernière vérification de la CIBLE avant de payer (faux = rien n'est dépensé) ;
- `own_blows`, `flying`               : attributs lus par sim.py (coups portés par la mécanique ; vol momentané) ;
- `on_kills(world, owner, units)`     : des monstres meurent sous SES coups ou sorts (si `counts_kills`) ;
- `on_loss(world, owner, u, loss)`    : dégâts que TOUTES les unités vont perdre à ce pas, armures comprises (si
  `guards`) : la mécanique peut en déplacer ou en retirer ; `u` = l'unité du héros vivant ;
- `on_factors(world, owner)`          : après le calcul des facteurs `f_*` de chaque régiment, avant les dégâts ;
- `ai_cast(world, owner, u)`          : réflexes du héros joué par l'IA (absent = règles génériques de sim.py) ;
- `thorns`, `rescue_r`, `ai_back`     : part des coups de mêlée renvoyée ; distance à laquelle il sauve un régiment
  chancelant ; recul de l'IA derrière ses lignes (None = réglage commun) ;
- `to`                                : fin du tracé d'un sort dessiné à la souris (x, y), None sans tracé ;
- `aim(sp)`                           : portée si un sort sans cible doit pour l'instant être visé (sinon None).

Principe général : le client JOUE, le serveur PLAFONNE. Un mini-jeu d'adresse est jugé par le client (horloge
locale) qui envoie un résumé ; la mécanique vérifie qu'il est possible (score au plus égal à la partition, cadence
bornée) avant d'appliquer l'effet. Services du monde utilisés ici : `World.hero_position`, `zone_damage`,
`nearest_monster`, `grant_gold`, `rally_zone`, `emit_fx`.

"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    import numpy as np

    from ..hero import Hero
    from ..sim import World
    from .spells import Play, SpellDef


class HeroMechanic:
    """Base : ne fait rien. Une mécanique concrète redéfinit les crochets dont elle a besoin."""

    own_blows = False      # vrai : sim.py ne lui fait infliger aucun dégât au contact, la mécanique porte ses coups
    counts_kills = False   # vrai : sim.py appelle on_kills
    flying = False         # vrai tant qu'il vole (World.refresh_hero après un changement)

    guards = False         # vrai : sim.py appelle on_loss
    thorns = 0.0
    rescue_r: float | None = None
    ai_back: float | None = None
    ai_cast = None
    to: tuple[float, float] | None = None

    def __init__(self, hero: Hero) -> None:
        self.hero = hero

    def on_loss(self, world: World, owner: int, u: int, loss: np.ndarray) -> None:
        pass

    def on_factors(self, world: World, owner: int) -> None:
        pass

    def on_cast(self, world: World, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pass

    def on_input(self, world: World, owner: int, data: dict[str, int]) -> bool:
        """Renvoie True si le message a été pris en compte (sert aux tests ; le client n'a pas de réponse)."""
        return False

    def on_tick(self, world: World, owner: int, dt: float, alive: bool) -> None:
        pass

    def on_death(self, world: World, owner: int) -> None:
        pass

    def on_kills(self, world: World, owner: int, units: np.ndarray) -> None:
        pass

    def state_for_client(self) -> dict | None:
        return None

    def public_state(self) -> dict:
        """Ajouté à l'état du héros que TOUS les joueurs reçoivent (`game.heroes`)."""
        return {}

    def blocks_cast(self) -> bool:
        return False

    def refuses(self, sp: SpellDef) -> bool:
        return False

    def pick(self, world: World, owner: int, sp: SpellDef, x: float, y: float, reg: int | None) -> bool:
        return True

    def aim(self, sp: SpellDef) -> float | None:
        """Portée (px) si ce sort SANS cible doit pour l'instant être visé (ex. : la carte de tarot en main se pose
        où l'on veut) ; None = le sort garde sa cible déclarée."""
        return None
