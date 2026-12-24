"""Excanor, champion du soleil : un colosse à la grande hache le jour, un homme frêle la nuit. Personnage du projet,
inspiré d'un héros de manga « fort le jour » : on garde l'idée, ni le nom exact, ni l'apparence, ni les répliques.
Sa puissance suit l'heure : tide.py. (Identifiant interne : `helior`, son premier nom ; le nom AFFICHÉ est dans
`HELIOR = HeroDef("helior", "Excanor", ...)`, en bas de ce fichier.)

Le SERVEUR décide de tout ; le client dessine les messages `fx` (client/src/heroes/tidefx.js).
0. Coups de hache (`helior_swing`) : lents (un toutes les SWING_EVERY), mais chacun touche tout ce qui est devant lui.
1. Soleil captif (`helior_orb_go` puis `helior_burst`) : un petit soleil lent qui brûle tout ce qu'il traverse jusqu'au
   point visé, où il éclate.
2. Fendoir solaire (`helior_cleave`) : grand coup de hache en arc ; longueur, ouverture et dégâts suivent l'heure.
3. Rayonnement (`helior_glow`) : pendant SHINE_TIME, il brûle les monstres proches et rend du moral aux régiments.
4. Ultime, Plein midi (`helior_noon_on`) : une explosion, puis NOON_TIME à la puissance de midi, même en pleine nuit.
"""
from __future__ import annotations

import math

from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef
from .tide import SOURCE, TideMechanic, aim_dir, at

# Valeurs (base, par niveau), x puissance de l'heure x puissance du sort (talents). Premiers jets, à régler en jouant.
SWING_EVERY = 1.6             # s entre deux coups de hache
SWING_SHARE = 0.60            # dégâts d'un coup à CHAQUE monstre = part de son attaque accumulée pendant SWING_EVERY
SWING_HALF = math.radians(95)
ORB_SPEED = 210.0             # px/s
ORB_EVERY = 0.2               # s entre deux brûlures
ORB_TICK = (20.0, 2.2)
ORB_BURST = (56.0, 6.2)
ORB_WIDE = 1.6                # rayon de l'éclatement, en rayons de la boule
CLEAVE_HIT = (80.0, 8.5)
CLEAVE_HALF = math.radians(50)     # demi-ouverture, avant la taille du moment (34° à minuit, 72° à midi)
CLEAVE_PUSH = 45.0            # px
SHINE_TIME = 8.0
SHINE_DPS = (15.0, 1.6)
SHINE_MORALE = 2.5            # par seconde, aux régiments proches
NOON_TIME = 10.0
NOON_HIT = (110.0, 11.0)


def grow(power: float) -> float:
    """Taille du moment (corps, allonge, fendoir) : 0,69 à minuit, 1,45 à midi. Jumeau : tidefx.js sizeFor."""
    return 0.72 + (power - 0.5) * 0.58


class HeliorMechanic(TideMechanic):
    kind = "helior"
    night = False
    own_blows = True

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.orbs: list[dict] = []
        self.shine = 0.0
        self.shine_r = self.shine_dps = self.shine_acc = 0.0
        self.wait = 0.0                # s avant le prochain coup de hache

    def modify(self, power: float) -> None:
        super().modify(power)
        self.hero.mods.add(SOURCE, Stat.RANGE, mult=grow(power))

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        if play.mode == "orb":
            ux, uy, d = aim_dir(pos, x, y)
            k = play.power * self.power
            self.orbs.append({"x": pos[0], "y": pos[1], "ux": ux, "uy": uy, "left": d, "acc": ORB_EVERY, "r": sp.radius,
                              "tick": at(ORB_TICK, level) * k, "burst": at(ORB_BURST, level) * k})
            self.fx(world, owner, "orb_go", (pos[0] + ux * d, pos[1] + uy * d), 0, pos, size=round(sp.radius),
                    dur=round(d / ORB_SPEED, 2))
        elif play.mode == "cleave":
            ux, uy, _ = aim_dir(pos, x, y)
            r, half = sp.radius * grow(self.power), CLEAVE_HALF * grow(self.power)
            units = world.monsters_in_cone(*pos, ux, uy, r, half)
            self.strike(world, owner, units, at(CLEAVE_HIT, level) * play.power * self.power)
            world.knock_units(*pos, units, CLEAVE_PUSH)
            self.wait = SWING_EVERY                           # ce coup compte aussi comme un coup de hache
            self._slash(world, owner, "cleave", pos, ux, uy, r, half)
        elif play.mode == "shine":
            self.shine, self.shine_acc = SHINE_TIME, 0.0
            self.shine_r, self.shine_dps = sp.radius, at(SHINE_DPS, level) * play.power
            self.fx(world, owner, "glow", pos, 0, pos, dur=SHINE_TIME, ring=round(sp.radius))
        elif play.mode == "noon":
            self.peak = NOON_TIME * play.power
            self.set_power(world, owner)
            self.strike(world, owner, world.monsters_near(*pos, sp.radius), at(NOON_HIT, level) * self.power)
            self.fx(world, owner, "noon_on", pos, sp.radius, pos, dur=round(self.peak, 2))

    def _slash(self, world, owner: int, kind: str, pos, ux: float, uy: float, r: float, half: float) -> None:
        self.fx(world, owner, kind, (pos[0] + ux * r, pos[1] + uy * r), 0, pos, len=round(r), half=round(half, 3))

    def _swing(self, world, owner: int, dt: float) -> None:
        """Coup de hache dès qu'un monstre est à portée : tout ce qui est devant lui encaisse."""
        self.wait = max(0.0, self.wait - dt)
        if self.wait > 1e-9:
            return
        pos, r = world.hero_position(owner), self.hero.stat(Stat.RANGE)
        near = world.nearest_monster(*pos, r)
        if near is None:
            return
        self.wait = SWING_EVERY
        ux, uy, _ = aim_dir(pos, *near)
        self.strike(world, owner, world.monsters_in_cone(*pos, ux, uy, r, SWING_HALF),
                    self.hero.stat(Stat.ATTACK) * SWING_EVERY * SWING_SHARE)
        self._slash(world, owner, "swing", pos, ux, uy, r, SWING_HALF)

    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        super().on_tick(world, owner, dt, alive)
        for o in self.orbs:                                   # une boule lancée continue même s'il tombe
            step = min(ORB_SPEED * dt, o["left"])
            o["x"], o["y"], o["left"] = o["x"] + o["ux"] * step, o["y"] + o["uy"] * step, o["left"] - step
            o["acc"] += dt
            if o["left"] <= 1e-6:
                r = o["r"] * ORB_WIDE
                self.strike(world, owner, world.monsters_near(o["x"], o["y"], r), o["burst"])
                self.fx(world, owner, "burst", (o["x"], o["y"]), r, (o["x"], o["y"]))
            elif o["acc"] >= ORB_EVERY - 1e-9:
                o["acc"] -= ORB_EVERY
                self.strike(world, owner, world.monsters_near(o["x"], o["y"], o["r"]), o["tick"])
        self.orbs = [o for o in self.orbs if o["left"] > 1e-6]
        if alive:
            self._swing(world, owner, dt)
        if self.shine > 0 and alive:
            self.shine = max(0.0, self.shine - dt)
            self.shine_acc += dt
            if self.shine_acc >= 0.5 - 1e-9:
                self.shine_acc -= 0.5
                pos = world.hero_position(owner)
                self.strike(world, owner, world.monsters_near(*pos, self.shine_r), self.shine_dps * self.power * 0.5)
                world.rally_zone(owner, *pos, self.shine_r, SHINE_MORALE * 0.5)

    def on_death(self, world, owner: int) -> None:
        self.shine = self.wait = 0.0
        super().on_death(world, owner)

    def public_state(self) -> dict:
        return {**super().public_state(), "shine": round(self.shine, 1), "shine_r": round(self.shine_r)}

    def state_for_client(self) -> dict:
        return {**super().state_for_client(), "shine": round(self.shine, 2), "shine_r": round(self.shine_r),
                "wide": ORB_WIDE, "grow": round(grow(self.power), 3), "half": round(CLEAVE_HALF * grow(self.power), 3)}


def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


HELIOR_SPELLS = (
    _spell("helior_orb", "Soleil captif",
           "Lance un petit soleil : lent, il brûle tout ce qu'il traverse, puis éclate au point visé.", "orb",
           mana=40, cooldown=9, radius=64, target="point", range=460),
    _spell("helior_slam", "Fendoir solaire",
           "Grand coup de hache devant lui, qui repousse un peu. Portée, ouverture et dégâts suivent l'heure : "
           "immense à midi, court et étroit à minuit.", "cleave",
           mana=40, cooldown=9, radius=150, target="point", range=150),
    _spell("helior_shine", "Rayonnement",
           "Pendant 8 s, brûle les monstres proches et rend du moral aux régiments alentour, alliés compris.", "shine",
           mana=55, cooldown=24, radius=170),
    _spell("helior_noon", "Plein midi",
           "Une explosion solaire, puis 10 s à sa puissance maximale, même en pleine nuit.", "noon",
           mana=110, cooldown=90, radius=260, level=6),
)

F, M, Z = "Fournaise", "Hache", "Zénith"
HELIOR_TALENTS = (
    TalentNode("braises", "Braises vives", "Soleil captif : +15 % de dégâts.", F, 2,
               (SpellBonus("helior_orb", damage=0.15),), ranks=3),
    TalentNode("reserve", "Réserve solaire", "+40 de mana max.", F, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("couronne", "Couronne", "Soleil captif : boule plus large de 12 px.", F, 5,
               (SpellBonus("helior_orb", radius=12),), ranks=2, requires=("braises",)),
    TalentNode("ardeur", "Ardeur", "+1,5 mana régénéré par seconde.", F, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("reserve",)),
    TalentNode("orbite", "Longue orbite", "Soleil captif : 2 s de recharge en moins, +80 px de portée.", F, 13,
               (SpellBonus("helior_orb", cooldown=-2, range=80),), requires=("couronne",)),
    TalentNode("supernova", "Supernova", "Soleil captif : +50 % de dégâts.", F, 17,
               (SpellBonus("helior_orb", damage=0.50),), requires=("orbite", "ardeur")),
    TalentNode("poigne", "Poigne", "Fendoir solaire : +15 % de dégâts.", M, 2,
               (SpellBonus("helior_slam", damage=0.15),), ranks=3),
    TalentNode("carrure", "Carrure", "+8 % de PV max.", M, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("onde", "Long manche", "Fendoir solaire : +15 px de portée.", M, 5,
               (SpellBonus("helior_slam", radius=15),), ranks=2, requires=("poigne",)),
    TalentNode("plastron", "Plastron doré", "+7 d'armure.", M, 9, (StatBonus(Stat.ARMOR, flat=7),), ranks=2,
               requires=("carrure",)),
    TalentNode("cadence", "Cadence", "Fendoir solaire : 3 s de recharge en moins.", M, 13,
               (SpellBonus("helior_slam", cooldown=-3),), requires=("onde",)),
    TalentNode("seisme", "Éclipse", "Fendoir solaire : +50 % de dégâts, +20 px de portée.", M, 17,
               (SpellBonus("helior_slam", damage=0.50, radius=20),), requires=("cadence", "plastron")),
    TalentNode("chaleur", "Chaleur", "Rayonnement : +20 % de dégâts.", Z, 2,
               (SpellBonus("helior_shine", damage=0.20),), ranks=3),
    TalentNode("foulee", "Foulée", "+5 % de vitesse de déplacement.", Z, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.05),), ranks=2),
    TalentNode("eclat", "Grand éclat", "Rayonnement : +20 px de rayon, 2 s de recharge en moins.", Z, 5,
               (SpellBonus("helior_shine", radius=20, cooldown=-2),), ranks=2, requires=("chaleur",)),
    TalentNode("solstice", "Solstice", "Plein midi : +15 % de durée.", Z, 9,
               (SpellBonus("helior_noon", damage=0.15),), ranks=2, requires=("foulee",)),
    TalentNode("aurore", "Aurore", "Rayonnement : 15 mana en moins, 3 s de recharge en moins.", Z, 13,
               (SpellBonus("helior_shine", mana=-15, cooldown=-3),), requires=("eclat",)),
    TalentNode("apogee", "Apogée", "Plein midi : +25 % de durée, 20 s de recharge en moins.", Z, 17,
               (SpellBonus("helior_noon", damage=0.25, cooldown=-20),), requires=("aurore", "solstice")),
)

HELIOR = HeroDef("helior", "Excanor", Stats({
    Stat.HP: (980.0, 62.0),
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (32.0, 2.8),
    Stat.ARMOR: (16.0, 1.8),
    Stat.MOVE_SPEED: 94.0,
    Stat.RANGE: 66.0,                 # allonge de la hache, x taille du moment
    Stat.ATTACK_SPEED: round(1 / SWING_EVERY, 2),
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (210.0, 11.0),
    Stat.MANA_REGEN: (3.2, 0.25),
}), HELIOR_SPELLS, HELIOR_TALENTS, desc="Champion du soleil à la grande hache : colosse le jour, au plus fort à midi ; "
                                        "frêle la nuit, sauf pendant son ultime.",
   role="Fort le jour", mechanic=HeliorMechanic)
