"""Hélior, champion du soleil : un colosse le jour, un petit porteur de lanterne la nuit. Personnage ORIGINAL du projet
(l'utilisateur pensait à un héros de manga « fort le jour » : on garde l'idée, ni le nom, ni l'apparence, ni les
répliques). Sa puissance suit l'heure : tide.py.

Le SERVEUR décide de tout ; le client dessine les messages `fx` (client/src/heroes/tidefx.js).
1. Soleil captif (`helior_orb_go` puis `helior_burst`) : une boule lente qui brûle tout ce qu'elle traverse jusqu'au
   point visé, où elle éclate.
2. Marteau du zénith (`helior_quake`) : frappe tout autour de lui et repousse.
3. Rayonnement (`helior_glow`) : pendant SHINE_TIME, il brûle les monstres proches et rend du moral aux régiments.
4. Ultime, Plein midi (`helior_noon_on`) : une explosion, puis NOON_TIME à la puissance de midi, même en pleine nuit.
"""
from __future__ import annotations

from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef
from .tide import TideMechanic, aim_dir, at

# Valeurs (base, par niveau), x puissance de l'heure x puissance du sort (talents). Premiers jets, à régler en jouant.
ORB_SPEED = 230.0             # px/s
ORB_EVERY = 0.25              # s entre deux brûlures
ORB_TICK = (14.0, 1.5)
ORB_BURST = (56.0, 6.2)
ORB_WIDE = 1.6                # rayon de l'éclatement, en rayons de la boule
SLAM_HIT = (55.0, 6.0)
SLAM_PUSH = 70.0              # px
SHINE_TIME = 8.0
SHINE_DPS = (15.0, 1.6)
SHINE_MORALE = 2.5            # par seconde, aux régiments proches
NOON_TIME = 10.0
NOON_HIT = (110.0, 11.0)


class HeliorMechanic(TideMechanic):
    kind = "helior"
    night = False

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.orbs: list[dict] = []
        self.shine = 0.0
        self.shine_r = self.shine_dps = self.shine_acc = 0.0

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        if play.mode == "orb":
            ux, uy, d = aim_dir(pos, x, y)
            k = play.power * self.power
            self.orbs.append({"x": pos[0], "y": pos[1], "ux": ux, "uy": uy, "left": d, "acc": 0.0, "r": sp.radius,
                              "tick": at(ORB_TICK, level) * k, "burst": at(ORB_BURST, level) * k})
            self.fx(world, owner, "orb_go", (pos[0] + ux * d, pos[1] + uy * d), 0, pos, size=round(sp.radius),
                    dur=round(d / ORB_SPEED, 2))
        elif play.mode == "slam":
            units = world.monsters_near(*pos, sp.radius)
            self.strike(world, owner, units, at(SLAM_HIT, level) * play.power * self.power)
            world.knock_units(*pos, units, SLAM_PUSH)
            self.fx(world, owner, "quake", pos, sp.radius, pos)
        elif play.mode == "shine":
            self.shine, self.shine_acc = SHINE_TIME, 0.0
            self.shine_r, self.shine_dps = sp.radius, at(SHINE_DPS, level) * play.power
            self.fx(world, owner, "glow", pos, 0, pos, dur=SHINE_TIME, ring=round(sp.radius))
        elif play.mode == "noon":
            self.peak = NOON_TIME * play.power
            self.set_power(world, owner)
            self.strike(world, owner, world.monsters_near(*pos, sp.radius), at(NOON_HIT, level) * self.power)
            self.fx(world, owner, "noon_on", pos, sp.radius, pos, dur=round(self.peak, 2))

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
        if self.shine > 0 and alive:
            self.shine = max(0.0, self.shine - dt)
            self.shine_acc += dt
            if self.shine_acc >= 0.5 - 1e-9:
                self.shine_acc -= 0.5
                pos = world.hero_position(owner)
                self.strike(world, owner, world.monsters_near(*pos, self.shine_r), self.shine_dps * self.power * 0.5)
                world.rally_zone(owner, *pos, self.shine_r, SHINE_MORALE * 0.5)

    def on_death(self, world, owner: int) -> None:
        self.shine = 0.0
        super().on_death(world, owner)

    def public_state(self) -> dict:
        return {**super().public_state(), "shine": round(self.shine, 1), "shine_r": round(self.shine_r)}

    def state_for_client(self) -> dict:
        return {**super().state_for_client(), "shine": round(self.shine, 2), "shine_r": round(self.shine_r),
                "wide": ORB_WIDE}


def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


HELIOR_SPELLS = (
    _spell("helior_orb", "Soleil captif",
           "Lance une boule de soleil lente : elle brûle tout ce qu'elle traverse, puis éclate au point visé.", "orb",
           mana=40, cooldown=9, radius=60, target="point", range=460),
    _spell("helior_slam", "Marteau du zénith",
           "Abat son marteau : blesse et repousse tous les monstres autour de lui.", "slam",
           mana=40, cooldown=10, radius=130),
    _spell("helior_shine", "Rayonnement",
           "Pendant 8 s, brûle les monstres proches et rend du moral aux régiments alentour, alliés compris.", "shine",
           mana=55, cooldown=24, radius=170),
    _spell("helior_noon", "Plein midi",
           "Une explosion solaire, puis 10 s à sa puissance maximale, même en pleine nuit.", "noon",
           mana=110, cooldown=90, radius=260, level=6),
)

F, M, Z = "Fournaise", "Marteau", "Zénith"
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
    TalentNode("poigne", "Poigne", "Marteau du zénith : +15 % de dégâts.", M, 2,
               (SpellBonus("helior_slam", damage=0.15),), ranks=3),
    TalentNode("carrure", "Carrure", "+8 % de PV max.", M, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("onde", "Onde large", "Marteau du zénith : +15 px de rayon.", M, 5,
               (SpellBonus("helior_slam", radius=15),), ranks=2, requires=("poigne",)),
    TalentNode("plastron", "Plastron doré", "+7 d'armure.", M, 9, (StatBonus(Stat.ARMOR, flat=7),), ranks=2,
               requires=("carrure",)),
    TalentNode("cadence", "Cadence", "Marteau du zénith : 3 s de recharge en moins.", M, 13,
               (SpellBonus("helior_slam", cooldown=-3),), requires=("onde",)),
    TalentNode("seisme", "Séisme", "Marteau du zénith : +50 % de dégâts, +20 px de rayon.", M, 17,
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

HELIOR = HeroDef("helior", "Hélior", Stats({
    Stat.HP: (980.0, 62.0),
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (32.0, 2.8),
    Stat.ARMOR: (16.0, 1.8),
    Stat.MOVE_SPEED: 94.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (210.0, 11.0),
    Stat.MANA_REGEN: (3.2, 0.25),
}), HELIOR_SPELLS, HELIOR_TALENTS, desc="Champion du soleil : colosse le jour, au plus fort à midi ; faible et frêle "
                                        "la nuit, sauf pendant son ultime.",
   role="Fort le jour", mechanic=HeliorMechanic)
