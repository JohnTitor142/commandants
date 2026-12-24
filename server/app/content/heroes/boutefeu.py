"""Boutefeu : un vieil artificier barbu, tonneau de poudre sur le dos (idée de l'utilisateur, docs/heroes/idees.md).

Particularité : il PRÉPARE le terrain. Ses explosifs ont une mèche : il faut prévoir où la horde sera.
Le SERVEUR décide de tout ; le client ne fait que dessiner les messages `fx` ci-dessous.
1. Baril de poudre (`boutefeu_drop` puis `boutefeu_blast`) : posé à ses pieds, il explose en CROIX après FUSE s. Les
   bras de la croix s'arrêtent aux rochers. Un baril touché par une explosion saute à son tour (réaction en chaîne).
   Au départ : un seul petit baril, à longue mèche, cher en mana (24/12, demande de l'utilisateur). Longueur des bras,
   mèche, recharge et nombre de barils sont les PROGRÈS du héros (branche Poudre).
2. Boulet humain (`boutefeu_rush`) : roulé en boule, il fonce tout droit et projette les monstres (sauf les boss) ; le
   terrain l'arrête.
3. Fiole de givre (`boutefeu_flask` puis `boutefeu_ice`) : gèle sur place les monstres de la zone pendant ICE_TIME (ni
   marche, ni attaque) ; un boss est seulement ralenti.
4. Ultime, Grand Tonnerre (`boutefeu_plant`, puis `boutefeu_charge`, puis `boutefeu_boom`) : une bombe à poser À
   L'AVANCE. Il s'arrête PLANT_TIME s à ses pieds (ni marche, ni coup, ni sort) ; bouger annule la pose et rend le mana
   (`boutefeu_abort`), mourir la fait perdre. Posée, elle saute BOOM_FUSE s plus tard : dégâts maximaux au centre, elle
   projette ce qui survit et fait sauter les barils de la zone.
Les explosifs déjà posés sautent même si le Boutefeu meurt. Aucun ne blesse les soldats.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

# Valeurs (base, par niveau), multipliées par la puissance du sort (talents). Premiers jets : à régler en jouant.
FUSE = 4.0                    # s : mèche d'un baril...
FUSE_TALENT, FUSE_CUT = "meche", 0.7   # ... raccourcie d'autant par rang
KEG_HIT = (85.0, 10.0)
ARM_W = 28.0                  # px : demi-largeur d'un bras de la croix
ARM_STEP = 8.0                # px : pas de recherche d'un rocher le long d'un bras ou d'une roulade
ROLL_SPEED = 380.0            # px/s
ROLL_HIT = (45.0, 5.0)
ROLL_KNOCK = 90.0             # px
ICE_FUSE = 0.8                # s
ICE_TIME = 3.0                # s
ICE_HIT = (25.0, 3.0)
BOSS_SLOW = 0.5               # un boss ne gèle pas : il est ralenti
PLANT_TIME = 5.0              # s immobile pour poser la bombe...
PLANT_RETRY = 3.0             # s de recharge si la pose est interrompue par un déplacement
BOOM_FUSE = 15.0              # ... puis s avant l'explosion
BOOM_HIT = (1100.0, 90.0)     # au centre...
BOOM_EDGE = 0.4               # ... et cette part au bord de la zone
BOOM_KNOCK = 120.0            # px
KEG_TALENTS = ("ceinture", "charrette")   # +1 baril simultané par rang
ICE_TALENT = "hiver"          # +1 s de gel


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


@dataclass
class Bomb:
    id: int
    kind: str                 # "keg", "ice", "boom"
    x: float
    y: float
    r: float                  # longueur d'un bras (baril) ou rayon
    dmg: float
    left: float               # s de mèche


class BoutefeuMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.bombs: list[Bomb] = []
        self.roll: dict | None = None
        self.plant: dict | None = None               # bombe en cours de pose
        self.serial = 0

    @property
    def kegs(self) -> int:
        return sum(b.kind == "keg" for b in self.bombs)

    @property
    def kegs_max(self) -> int:
        return 1 + sum(self.hero.ranks.get(t, 0) for t in KEG_TALENTS)

    @property
    def fuse(self) -> float:
        return FUSE - FUSE_CUT * self.hero.ranks.get(FUSE_TALENT, 0)

    def blocks_cast(self) -> bool:
        return self.roll is not None or self.plant is not None

    def refuses(self, sp: SpellDef) -> bool:
        return sp.id == "boutefeu_keg" and self.kegs >= self.kegs_max

    # ---- lancement
    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        if play.mode == "keg":
            self._place(world, owner, "boutefeu_drop", Bomb(0, "keg", *pos, sp.radius, at(KEG_HIT, level) * play.power,
                                                            self.fuse), pos)
        elif play.mode == "ice":
            self._place(world, owner, "boutefeu_flask", Bomb(0, "ice", x, y, sp.radius, at(ICE_HIT, level) * play.power,
                                                             ICE_FUSE), pos)
        elif play.mode == "boom":
            world.stop_hero(owner, *pos)
            world.hold_hero(owner, lock=False, mute=True)
            self.serial += 1
            self.plant = {"id": self.serial, "at": pos, "left": PLANT_TIME, "r": sp.radius, "mana": sp.mana,
                          "dmg": at(BOOM_HIT, level) * play.power}
            self._fx(world, owner, "boutefeu_plant", *pos, sp.radius, pos, id=self.serial, dur=PLANT_TIME)
        elif play.mode == "roll":
            face = math.atan2(y - pos[1], x - pos[0])         # une DIRECTION : toujours toute la portée
            d = world.clear_run(*pos, face, sp.range, ARM_STEP)
            if d <= 0:                                        # nez contre un rocher : il roule sur place
                d = 1.0
                end = pos
            else:
                end = (pos[0] + math.cos(face) * d, pos[1] + math.sin(face) * d)
            self.roll = {"from": pos, "to": end, "t": 0.0, "dur": max(0.2, d / ROLL_SPEED), "face": face,
                         "r": sp.radius, "dmg": at(ROLL_HIT, level) * play.power, "struck": set()}
            world.stop_hero(owner, *end)
            world.hold_hero(owner, lock=True, mute=True)
            self._fx(world, owner, "boutefeu_rush", *end, sp.radius, pos, dur=round(self.roll["dur"], 2))

    def _fx(self, world, owner: int, kind: str, x: float, y: float, r: float, src, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(x), "y": round(y),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": 0, **extra})

    def _place(self, world, owner: int, kind: str, b: Bomb, src) -> None:
        self.serial += 1
        b.id = self.serial
        self.bombs.append(b)
        self._fx(world, owner, kind, b.x, b.y, b.r, src, id=b.id, dur=b.left)

    # ---- à chaque pas
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        if self.roll is not None and alive:
            self._roll(world, owner, dt)
        if self.plant is not None and alive:
            self._planting(world, owner, dt)
        for b in self.bombs:
            b.left -= dt
        while due := next((b for b in self.bombs if b.left <= 1e-9), None):   # l'une peut en déclencher d'autres
            self.bombs.remove(due)
            self._explode(world, owner, due)

    def on_death(self, world, owner: int) -> None:
        self.roll = None
        if self.plant is not None:
            self._abort(world, owner)
        world.hold_hero(owner, lock=False)

    def _abort(self, world, owner: int) -> None:
        p, self.plant = self.plant, None
        world.hold_hero(owner, lock=False)
        self._fx(world, owner, "boutefeu_abort", *p["at"], p["r"], p["at"], id=p["id"])

    def _planting(self, world, owner: int, dt: float) -> None:
        p = self.plant
        if world.hero_marches(owner):                         # il a reçu un ordre : pose annulée, mana rendu
            self._abort(world, owner)
            h = self.hero
            h.mana = min(h.mana_max, h.mana + p["mana"])
            h.cooldowns[3] = min(h.cooldowns[3], PLANT_RETRY)
            return
        p["left"] -= dt
        if p["left"] <= 1e-9:
            self.plant = None
            world.hold_hero(owner, lock=False)
            self._place(world, owner, "boutefeu_charge", Bomb(0, "boom", *p["at"], p["r"], p["dmg"], BOOM_FUSE),
                        p["at"])

    def _roll(self, world, owner: int, dt: float) -> None:
        f = self.roll
        (ax, ay), (bx, by) = f["from"], f["to"]
        k0 = min(1.0, f["t"] / f["dur"])
        f["t"] += dt
        k = min(1.0, f["t"] / f["dur"])
        x0, y0, x, y = (ax + (bx - ax) * k0, ay + (by - ay) * k0, ax + (bx - ax) * k, ay + (by - ay) * k)
        world.carry_hero(owner, x, y, f["face"])
        near = world.monsters_along(x0, y0, x, y, f["r"])
        new = near[[int(u) not in f["struck"] for u in near]] if len(near) else near
        if len(new):
            f["struck"].update(int(u) for u in new)
            world.hit_units(owner, new, f["dmg"])
            # poussés depuis un point situé DERRIÈRE lui : vers l'avant et les côtés
            world.knock_units(x0 - math.cos(f["face"]) * f["r"], y0 - math.sin(f["face"]) * f["r"], new, ROLL_KNOCK)
        if k >= 1.0:
            self.roll = None
            world.hold_hero(owner, lock=False)

    def _explode(self, world, owner: int, b: Bomb) -> None:
        pos = (b.x, b.y)
        if b.kind == "keg":
            # bras : droite, bas, gauche, haut
            arms = [world.clear_run(b.x, b.y, i * math.pi / 2, b.r, ARM_STEP) for i in range(4)]
            tips = ((b.x - arms[2], b.y, b.x + arms[0], b.y), (b.x, b.y - arms[3], b.x, b.y + arms[1]))
            units = np.union1d(*(world.monsters_along(*t, ARM_W) for t in tips))
            world.hit_units(owner, units, b.dmg)
            for o in self.bombs:                              # réaction en chaîne
                if o.kind == "keg" and any(_near(o.x, o.y, *t) <= ARM_W for t in tips):
                    o.left = 0.0
            self._fx(world, owner, "boutefeu_blast", *pos, b.r, pos, id=b.id, arms=[round(a) for a in arms], w=ARM_W)
            return
        units = world.monsters_near(*pos, b.r)
        if b.kind == "ice":
            secs = ICE_TIME + self.hero.ranks.get(ICE_TALENT, 0)
            world.hit_units(owner, units, b.dmg)
            world.freeze_units(units, secs, BOSS_SLOW)
            self._fx(world, owner, "boutefeu_ice", *pos, b.r, pos, id=b.id, dur=secs)
            return
        d = np.hypot(world.x[units] - b.x, world.y[units] - b.y) / b.r
        world.hit_units(owner, units, b.dmg * (1.0 - (1.0 - BOOM_EDGE) * d))
        world.knock_units(*pos, units, BOOM_KNOCK)
        for o in self.bombs:
            if o.kind == "keg" and math.hypot(o.x - b.x, o.y - b.y) <= b.r:
                o.left = 0.0
        self._fx(world, owner, "boutefeu_boom", *pos, b.r, pos, id=b.id)

    def state_for_client(self) -> dict:
        return {"kind": "boutefeu", "busy": self.blocks_cast(), "kegs": self.kegs, "kegs_max": self.kegs_max}


def _near(x: float, y: float, ax: float, ay: float, bx: float, by: float) -> float:
    """Distance d'un point à un segment horizontal ou vertical (a <= b)."""
    return math.hypot(x - min(max(x, ax), bx), y - min(max(y, ay), by))


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "point", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


BOUTEFEU_SPELLS = (
    _spell("boutefeu_keg", "Baril de poudre",
           "Pose un baril à ses pieds : après 4 s, il explose en petite croix et fait sauter les barils voisins. "
           "Taille, mèche, recharge et nombre de barils (1 à 5) s'améliorent avec les talents.", "keg", mana=30,
           cooldown=7, radius=80, target="none"),
    _spell("boutefeu_roll", "Boulet humain",
           "Se roule en boule et fonce tout droit : les monstres sur son passage sont blessés et projetés.", "roll",
           mana=35, cooldown=9, radius=42, range=380),
    _spell("boutefeu_frost", "Fiole de givre",
           "Lance une fiole qui gèle un petit groupe sur place pendant 3 s (les boss sont ralentis). "
           "La zone s'agrandit avec les talents.", "ice",
           mana=50, cooldown=16, radius=60, range=380),
    _spell("boutefeu_ultimate", "Grand Tonnerre",
           "S'arrête 5 s pour poser une bombe à ses pieds (bouger annule la pose) ; 15 s plus tard, elle rase une zone "
           "immense. Dégâts maximaux au centre.", "boom", mana=140,
           cooldown=110, radius=360, target="none", level=6),
)

P, M, G = "Poudre", "Boulet", "Alchimie"
BOUTEFEU_TALENTS = (
    # Poudre : les barils
    TalentNode("grenaille", "Grenaille", "Baril : bras de la croix +30 px.", P, 2,
               (SpellBonus("boutefeu_keg", radius=30),), ranks=3),
    TalentNode("ceinture", "Ceinture d'artificier", "+1 baril posé en même temps, 1 s de recharge en moins.", P, 3,
               (SpellBonus("boutefeu_keg", cooldown=-1),), ranks=2),
    TalentNode(FUSE_TALENT, "Mèche courte", "Baril : explose 0,7 s plus tôt, 1 mana de moins.", P, 4,
               (SpellBonus("boutefeu_keg", mana=-1),), ranks=3),
    TalentNode("poudre", "Poudre fine", "Baril : +15 % de dégâts.", P, 5,
               (SpellBonus("boutefeu_keg", damage=0.15),), ranks=3, requires=("grenaille",)),
    TalentNode("charrette", "Charrette de poudre", "+1 baril posé en même temps, 1,5 s de recharge en moins.", P, 9,
               (SpellBonus("boutefeu_keg", cooldown=-1.5),), ranks=2, requires=("ceinture",)),
    TalentNode("noire", "Poudre noire", "Baril : +35 % de dégâts.", P, 13,
               (SpellBonus("boutefeu_keg", damage=0.35),), requires=("poudre",)),
    TalentNode("tonnerre", "Maître du tonnerre", "Grand Tonnerre : +35 % de dégâts, 25 s de recharge en moins.", P, 17,
               (SpellBonus("boutefeu_ultimate", damage=0.35, cooldown=-25),), requires=("noire", "charrette")),
    # Boulet : le corps à corps et la résistance
    TalentNode("tablier", "Tablier de cuir", "+6 d'armure.", M, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("elan", "Élan", "Boulet humain : +60 px de distance.", M, 2,
               (SpellBonus("boutefeu_roll", range=60),), ranks=2),
    TalentNode("trapu", "Trapu", "+10 % de PV max.", M, 5, (StatBonus(Stat.HP, mult=0.10),), ranks=2,
               requires=("tablier",)),
    TalentNode("bottes", "Bottes ferrées", "+6 % de vitesse de déplacement.", M, 9,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2, requires=("elan",)),
    TalentNode("rebond", "Rebond", "Boulet humain : +50 % de dégâts, 3 s de recharge en moins.", M, 13,
               (SpellBonus("boutefeu_roll", damage=0.5, cooldown=-3),), requires=("bottes",)),
    TalentNode("demolition", "Boule de démolition", "Boulet humain : +25 px de largeur, +50 % de dégâts.", M, 17,
               (SpellBonus("boutefeu_roll", radius=25, damage=0.5),), requires=("rebond", "trapu")),
    # Alchimie : le givre et le mana
    TalentNode("sacoche", "Sacoche pleine", "+40 de mana max.", G, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("verre", "Verre soufflé", "Fiole de givre : +20 px de zone.", G, 2,
               (SpellBonus("boutefeu_frost", radius=20),), ranks=3),
    TalentNode("melange", "Mélange secret", "+1,5 mana régénéré par seconde.", G, 5,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("sacoche",)),
    TalentNode("lancer", "Bon lanceur", "Fiole de givre : +70 px de portée, 2 s de recharge en moins.", G, 9,
               (SpellBonus("boutefeu_frost", range=70, cooldown=-2),), ranks=2, requires=("verre",)),
    TalentNode(ICE_TALENT, "Hiver en bouteille", "Fiole de givre : le gel dure 1 s de plus, +10 px de zone.", G, 13,
               (SpellBonus("boutefeu_frost", radius=10),), requires=("lancer",)),
    TalentNode("cratere", "Cratère", "Grand Tonnerre : +70 px de zone, +20 % de dégâts.", G, 17,
               (SpellBonus("boutefeu_ultimate", radius=70, damage=0.20),), requires=(ICE_TALENT, "melange")),
)

BOUTEFEU = HeroDef("boutefeu", "Boutefeu", Stats({
    Stat.HP: (880.0, 58.0),
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (28.0, 2.4),
    Stat.ARMOR: (10.0, 1.4),
    Stat.MOVE_SPEED: 97.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (180.0, 12.0),
    Stat.MANA_REGEN: (3.0, 0.2),
}), BOUTEFEU_SPELLS, BOUTEFEU_TALENTS, desc="Un vieil artificier : barils qui explosent en croix et s'enchaînent, "
                                            "roulade qui renverse la horde, givre, et une bombe à poser à l'avance.",
   role="Explosifs, contrôle", mechanic=BoutefeuMechanic)
