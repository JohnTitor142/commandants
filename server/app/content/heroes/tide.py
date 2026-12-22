"""Héros liés au jour ou à la nuit : base commune de Hélior (le jour) et de Dracula (la nuit).

Leur PUISSANCE suit l'heure de la partie (content/daytime.py) : au-dessus de 1 pendant leur période, au plus haut à midi
(ou à minuit) ; en dessous de 1 pendant l'autre, au plus bas à minuit (ou à midi). Elle multiplie l'attaque et les
dégâts des sorts, l'armure (au carré : la différence se sent) et, plus légèrement, la vitesse. Les PV ne changent pas.
Leur ultime impose l'heure de leur apogée pour eux seuls, à n'importe quelle heure (`peak`).
"""
from __future__ import annotations

import numpy as np

from ..daytime import height, is_night
from ..mechanics import HeroMechanic
from ..stats import Stat

STRONG = (1.15, 0.60)          # bonne période : au bord, puis en plus à l'apogée (1,75)
WEAK = (0.75, 0.30)            # mauvaise période : au bord, puis en moins au pire moment (0,45)
PEAK = 1.75                    # pendant l'ultime
SPEED_PART = 0.25              # part de la puissance qui passe dans la vitesse
STEP = 0.05                    # statistiques recalculées par paliers (pas à chaque pas de simulation)
SOURCE = "heure"


def tide(t: float, night: bool) -> float:
    """Puissance à l'heure `t` d'un héros de nuit (`night`) ou de jour."""
    h = abs(height(t))
    return STRONG[0] + STRONG[1] * h if is_night(t) == night else WEAK[0] - WEAK[1] * h


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


class TideMechanic(HeroMechanic):
    kind = ""
    night = False

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.power = 1.0
        self.applied = 1.0             # palier recopié dans les statistiques
        self.peak = 0.0                # s restantes de l'ultime

    def set_power(self, world, owner: int) -> None:
        """Puissance du moment, recopiée dans les statistiques quand elle change de palier."""
        self.power = PEAK if self.peak > 0 else tide(world.day_t, self.night)
        step = round(round(self.power / STEP) * STEP, 2)
        if step != self.applied:
            self.applied = step
            self.hero.mods.remove(SOURCE)
            self.modify(step)
            world.refresh_hero(owner)

    def modify(self, power: float) -> None:
        self.hero.mods.add(SOURCE, Stat.ATTACK, mult=power)
        self.hero.mods.add(SOURCE, Stat.ARMOR, mult=power * power)
        self.hero.mods.add(SOURCE, Stat.MOVE_SPEED, mult=1.0 + SPEED_PART * (power - 1.0))

    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        if self.peak > 0:
            self.peak = max(0.0, self.peak - dt)
            if self.peak <= 1e-9:
                self.peak = 0.0
                if alive:
                    pos = world.hero_position(owner)
                    self.fx(world, owner, "peak_end", pos, 0, pos)
        self.set_power(world, owner)

    def on_death(self, world, owner: int) -> None:
        self.peak = 0.0
        self.set_power(world, owner)

    def fx(self, world, owner: int, kind: str, to, r: float, src, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": f"{self.kind}_{kind}", "owner": owner, "x": round(to[0]), "y": round(to[1]),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": 0, **extra})

    def strike(self, world, owner: int, units: np.ndarray, amount: float) -> float:
        """Blesse ces monstres ; renvoie les PV vraiment retirés (rien pour ce qui dépasse la vie d'un mourant)."""
        if not len(units):
            return 0.0
        left = np.maximum(0.0, world.hp[units] - world.spell_dmg[units])
        world.hit_units(owner, units, amount)
        return float(np.minimum(left, amount).sum())

    def public_state(self) -> dict:
        return {"power": round(self.power, 2), "peak": round(self.peak, 1)}

    def state_for_client(self) -> dict:
        return {"kind": self.kind, "night": self.night, "power": round(self.power, 2), "peak": round(self.peak, 2)}


def aim_dir(pos, x: float, y: float) -> tuple[float, float, float]:
    """Direction (unitaire) et distance du héros au point visé ; vers la droite si on vise le héros lui-même."""
    dx, dy = x - pos[0], y - pos[1]
    d = float(np.hypot(dx, dy))
    return (dx / d, dy / d, d) if d > 1.0 else (1.0, 0.0, 0.0)
