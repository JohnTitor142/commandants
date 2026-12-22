"""Dracula, le comte vampire (personnage du roman de Bram Stoker, 1897, domaine public ; dessin original du projet) :
redoutable la nuit, affaibli le jour. Sa puissance suit l'heure : tide.py. La nuit, ses coups le
soignent (Stat.LIFESTEAL).

Le SERVEUR décide de tout ; le client dessine les messages `fx` (client/src/heroes/tidefx.js).
1. Nuée de chauves-souris (`dracula_swarm`) : cône ; une part des PV pris le soigne.
2. Forme de brume (`dracula_fog`) : MIST_TIME hors d'atteinte et rapide ; il ne frappe ni ne lance de sort, mais blesse
   ceux qu'il traverse.
3. Morsure (`dracula_fang`) : le monstre le plus vigoureux de la zone perd beaucoup de PV, Dracula en regagne une bonne
   part. Personne dans la zone : rien n'est dépensé.
4. Ultime, Nuit sanglante (`dracula_blood`) : NIGHT_TIME à la puissance de minuit, même en plein jour ; les monstres
   proches se vident de leur sang et sont ralentis.
"""
from __future__ import annotations

import math

from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef
from .tide import SOURCE, TideMechanic, aim_dir, at

# Valeurs (base, par niveau), x puissance de l'heure x puissance du sort (talents). Premiers jets, à régler en jouant.
SWARM_HALF = math.radians(24)
SWARM_HIT = (60.0, 7.0)
SWARM_HEAL = 0.10             # part des PV pris rendue à Dracula
MIST_TIME = 2.5
MIST_SPEED = 1.6
MIST_R = 70.0
MIST_HIT = (16.0, 1.8)        # tous les MIST_EVERY
MIST_EVERY = 0.25
BITE_HIT = (220.0, 24.0)
BITE_HEAL = 0.6
NIGHT_TIME = 10.0
NIGHT_HIT = (12.0, 1.2)       # tous les 0,5 s
NIGHT_HEAL = 0.04
NIGHT_SLOW = 0.6
HEAL_CAP = 0.25               # un soin de sort ne rend pas plus que cette part des PV max (foule énorme)
MIST_SOURCE = "sort:brume"


class DraculaMechanic(TideMechanic):
    kind = "dracula"
    night = True

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.mist = self.mist_acc = self.mist_hit = 0.0
        self.night_r = self.night_hit = self.night_acc = 0.0

    def modify(self, power: float) -> None:
        super().modify(power)
        self.hero.mods.add(SOURCE, Stat.LIFESTEAL, mult=power if power > 1.0 else 0.0)

    def blocks_cast(self) -> bool:
        return self.mist > 0

    def _drink(self, world, owner: int, taken: float, share: float, cap: float = HEAL_CAP) -> None:
        world.heal_hero(owner, min(taken * share, cap * self.hero.hp_max))

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        k = play.power * self.power
        if play.mode == "swarm":
            ux, uy, _ = aim_dir(pos, x, y)
            units = world.monsters_in_cone(*pos, ux, uy, sp.radius, SWARM_HALF)
            self._drink(world, owner, self.strike(world, owner, units, at(SWARM_HIT, level) * k), SWARM_HEAL)
            self.fx(world, owner, "swarm", (pos[0] + ux * sp.radius, pos[1] + uy * sp.radius), 0, pos,
                    len=round(sp.radius), half=round(SWARM_HALF, 3))
        elif play.mode == "mist":
            self.mist, self.mist_acc = MIST_TIME, 0.0
            self.mist_hit = at(MIST_HIT, level) * play.power
            self.hero.mods.add(MIST_SOURCE, Stat.MOVE_SPEED, mult=MIST_SPEED)
            world.refresh_hero(owner)
            world.hold_hero(owner, lock=False, air=True)
            self.fx(world, owner, "fog", pos, 0, pos, dur=MIST_TIME)
        elif play.mode == "bite":
            units = world.monsters_near(x, y, sp.radius)
            if not len(units):                                # personne à mordre : sort rendu
                self.hero.mana = min(self.hero.mana_max, self.hero.mana + sp.mana)
                self.hero.cooldowns[self.hero.spells.index(sp)] = 0.5
                return
            u = units[[int(world.hp[units].argmax())]]
            self._drink(world, owner, self.strike(world, owner, u, at(BITE_HIT, level) * k), BITE_HEAL)
            self.fx(world, owner, "fang", (world.x[u[0]], world.y[u[0]]), 0, pos)
        elif play.mode == "night":
            self.peak = NIGHT_TIME
            self.set_power(world, owner)
            self.night_r, self.night_hit, self.night_acc = sp.radius, at(NIGHT_HIT, level) * play.power, 0.0
            self.fx(world, owner, "blood", pos, 0, pos, dur=NIGHT_TIME, ring=round(sp.radius))

    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        super().on_tick(world, owner, dt, alive)
        if not alive:
            return
        if self.mist > 0:
            self.mist -= dt
            self.mist_acc += dt
            if self.mist_acc >= MIST_EVERY - 1e-9:
                self.mist_acc -= MIST_EVERY
                self.strike(world, owner, world.monsters_near(*world.hero_position(owner), MIST_R),
                            self.mist_hit * self.power)
            if self.mist <= 1e-9:
                self._settle(world, owner)
        if self.peak > 0:
            self.night_acc += dt
            if self.night_acc >= 0.5 - 1e-9:
                self.night_acc -= 0.5
                units = world.monsters_near(*world.hero_position(owner), self.night_r)
                taken = self.strike(world, owner, units, self.night_hit * self.power)
                world.slow_units(units, NIGHT_SLOW, 0.7)
                self._drink(world, owner, taken, NIGHT_HEAL, cap=0.03)

    def _settle(self, world, owner: int) -> None:
        """Il reprend corps."""
        self.mist = 0.0
        self.hero.mods.remove(MIST_SOURCE)
        world.refresh_hero(owner)
        world.hold_hero(owner, lock=False)

    def on_death(self, world, owner: int) -> None:
        if self.mist > 0:
            self._settle(world, owner)
        super().on_death(world, owner)

    def public_state(self) -> dict:
        return {**super().public_state(), "mist": round(self.mist, 2), "night_r": round(self.night_r)}

    def state_for_client(self) -> dict:
        return {**super().state_for_client(), "mist": round(self.mist, 2), "half": round(SWARM_HALF, 3),
                "night_r": round(self.night_r)}


def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


DRACULA_SPELLS = (
    _spell("dracula_bats", "Nuée de chauves-souris",
           "Lâche une nuée devant lui : blesse tous les monstres du cône et lui rend une part des PV volés.", "swarm",
           mana=35, cooldown=8, radius=280, target="point", range=280),
    _spell("dracula_mist", "Forme de brume",
           "Pendant 2,5 s, intouchable et rapide ; il ne frappe plus mais blesse les monstres qu'il traverse.", "mist",
           mana=45, cooldown=16, radius=70),
    _spell("dracula_bite", "Morsure",
           "Mord le monstre le plus vigoureux de la zone visée : gros dégâts ; 60 % des PV pris "
           "le soignent (au plus un quart de ses PV max).", "bite",
           mana=45, cooldown=12, radius=90, target="point", range=320),
    _spell("dracula_night", "Nuit sanglante",
           "Pendant 10 s, puissance de minuit même en plein jour ; les monstres proches sont ralentis et se vident de "
           "leur sang, qui le soigne.", "night", mana=110, cooldown=95, radius=210, level=6),
)

N, V, C = "Nuée", "Brume", "Sang"
DRACULA_TALENTS = (
    TalentNode("crocs_fins", "Petits crocs", "Nuée de chauves-souris : +15 % de dégâts.", N, 2,
               (SpellBonus("dracula_bats", damage=0.15),), ranks=3),
    TalentNode("crypte", "Crypte profonde", "+40 de mana max.", N, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("envolee", "Longue envolée", "Nuée de chauves-souris : +35 px de longueur.", N, 5,
               (SpellBonus("dracula_bats", radius=35, range=35),), ranks=2, requires=("crocs_fins",)),
    TalentNode("veille", "Longue veille", "+1,5 mana régénéré par seconde.", N, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("crypte",)),
    TalentNode("essaim", "Essaim", "Nuée de chauves-souris : 2 s de recharge en moins.", N, 13,
               (SpellBonus("dracula_bats", cooldown=-2),), requires=("envolee",)),
    TalentNode("fleau", "Fléau ailé", "Nuée de chauves-souris : +50 % de dégâts.", N, 17,
               (SpellBonus("dracula_bats", damage=0.50),), requires=("essaim", "veille")),
    TalentNode("linceul", "Linceul", "Forme de brume : 2 s de recharge en moins.", V, 2,
               (SpellBonus("dracula_mist", cooldown=-2),), ranks=2),
    TalentNode("cape", "Cape doublée", "+6 d'armure.", V, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("miasme", "Miasme", "Forme de brume : +40 % de dégâts.", V, 5,
               (SpellBonus("dracula_mist", damage=0.40),), ranks=2, requires=("linceul",)),
    TalentNode("ombre", "Pas d'ombre", "+6 % de vitesse de déplacement.", V, 9,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2, requires=("cape",)),
    TalentNode("voile", "Voile léger", "Forme de brume : 20 mana en moins.", V, 13,
               (SpellBonus("dracula_mist", mana=-20),), requires=("miasme",)),
    TalentNode("spectre", "Spectre", "Forme de brume : 4 s de recharge en moins, +60 % de dégâts.", V, 17,
               (SpellBonus("dracula_mist", cooldown=-4, damage=0.60),), requires=("voile", "ombre")),
    TalentNode("sang_noble", "Sang noble", "+8 % de PV max.", C, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("soif", "Soif", "Morsure : +15 % de dégâts.", C, 2,
               (SpellBonus("dracula_bite", damage=0.15),), ranks=3),
    TalentNode("sangsue", "Sangsue", "+5 % de vol de vie sur ses coups (la nuit).", C, 5,
               (StatBonus(Stat.LIFESTEAL, flat=0.05),), ranks=2, requires=("sang_noble",)),
    TalentNode("eternite", "Éternité", "Nuit sanglante : +20 % de dégâts.", C, 9,
               (SpellBonus("dracula_night", damage=0.20),), ranks=2, requires=("soif",)),
    TalentNode("festin", "Festin", "Morsure : 3 s de recharge en moins.", C, 13,
               (SpellBonus("dracula_bite", cooldown=-3),), requires=("sangsue",)),
    TalentNode("prince", "Prince de la nuit", "Nuit sanglante : +40 px de rayon, 20 s de recharge en moins.", C, 17,
               (SpellBonus("dracula_night", radius=40, cooldown=-20),), requires=("festin", "eternite")),
)

DRACULA = HeroDef("dracula", "Dracula", Stats({
    Stat.HP: (880.0, 54.0),
    Stat.HP_REGEN: (1.5, 0.25),
    Stat.ATTACK: (32.0, 2.8),
    Stat.ARMOR: (10.0, 1.4),
    Stat.MOVE_SPEED: 100.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.LIFESTEAL: 0.12,
    Stat.MANA: (210.0, 11.0),
    Stat.MANA_REGEN: (3.2, 0.25),
}), DRACULA_SPELLS, DRACULA_TALENTS, desc="Le comte vampire : se nourrit de la horde la nuit, au plus fort à minuit ; "
                                          "affaibli le jour, sauf pendant son ultime.",
   role="Fort la nuit", mechanic=DraculaMechanic)
