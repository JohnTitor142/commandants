"""Dracula, le comte vampire (personnage du roman de Bram Stoker, 1897, domaine public ; dessin original du projet) :
redoutable la nuit, affaibli le jour, sans exception. Sa puissance suit l'heure : tide.py. La nuit, ses coups le
soignent (Stat.LIFESTEAL).

Le SERVEUR décide de tout ; le client dessine les messages `fx` (client/src/heroes/tidefx.js).
1. Nuée de chauves-souris (`dracula_swarm`) : cône ; une part des PV pris le soigne. Talents : elle repousse, ralentit,
   fait saigner. Tous les SWARM_EVERY lancers, elle part en trois vagues, de plus en plus nourrissantes.
2. Envol nocturne (`dracula_bat`, puis `dracula_rise`) : BAT_TIME en chauve-souris, par-dessus tout le terrain, ignoré
   des monstres ; en reprenant forme il les repousse et les rend vulnérables. Au-dessus d'un obstacle à la fin, il
   plane d'abord jusqu'au terrain libre le plus proche.
3. Morsure (`dracula_fang`, `dracula_drain`) : un MONSTRE (le plus vigoureux de la zone : gros dégâts, il en regagne une
   part) ou un RÉGIMENT ALLIÉ (il lui prend un peu de sang, sans tuer personne : il regagne une part de ses PV
   manquants et frappe plus fort un moment). Personne à mordre : rien n'est dépensé.
4. Ultime, Nuit sanglante (`dracula_blood`) : pendant NIGHT_TIME, les monstres proches se vident de leur sang, qui le
   soigne, et sont ralentis. Sa puissance reste celle de l'heure.
Propriété : chaque monstre qu'il tue (coups, sorts, saignement) a VAMP_CHANCE de se relever en vampire, qui se rue sur
les monstres pendant VAMP_TIME puis tombe en poussière (sim.py `raise_vampires`). Les vampires n'en créent pas d'autres.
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
SWARM_EVERY = 3               # tous les 3 lancers : une vague par valeur ci-dessous (part des PV pris rendue)
TRIPLE_HEAL = (0.10, 0.20, 0.30)
TRIPLE_GAP = 0.45             # s entre deux vagues
VAMP_CHANCE, VAMP_TIME = 0.10, 10.0
VAMP_ATK, VAMP_TOUGH = 4.0, 2.0         # x les dégâts et la résistance du monstre d'origine (x1 : 0,2 victime à cinq)
GUST_TALENT, GUST_PUSH = "bourrasque", 50.0                # px
NUMB_TALENT, NUMB_SLOW, NUMB_TIME = "engourdissement", 0.6, 3.0
BLEED_TALENT, BLEED_DPS, BLEED_TIME = "hemorragie", (14.0, 1.6), 4.0
BAT_TIME = 3.0
BAT_SPEED = 1.8               # x sa vitesse de marche
GLIDE_SPEED = 420.0           # px/s, vers le terrain libre s'il finit au-dessus d'un obstacle
RISE_PUSH = 100.0             # px
WEAK_MULT, WEAK_TIME = 1.5, 10.0
BITE_HIT = (220.0, 24.0)
BITE_HEAL = 0.6
ALLY_COST = 0.15              # part de ses PV max prise à chaque soldat du régiment mordu (jamais mortel)
ALLY_HEAL = 0.35              # part des PV MANQUANTS de Dracula rendue
ALLY_SLACK = 40.0             # px de tolérance : l'écran du joueur a un peu de retard
FURY_TALENT, FURY, FURY_STEP, FURY_TIME = "soif", 0.10, 0.05, 10.0     # +10 %, puis 15 et 20 % avec le talent
NIGHT_TIME = 15.0
NIGHT_HIT = (12.0, 1.2)       # tous les 0,5 s
NIGHT_HEAL = 0.06
NIGHT_SLOW = 0.6
HEAL_CAP = 0.25               # un soin de sort ne rend pas plus que cette part des PV max (foule énorme)
BAT_SOURCE, FURY_SOURCE = "sort:envol", "sort:sang"


class DraculaMechanic(TideMechanic):
    kind = "dracula"
    night = True
    counts_kills = True

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.bat = self.rise_r = 0.0
        self.glide: dict | None = None
        self.fury = self.fury_t = 0.0          # bonus de dégâts (0,1 = +10 %) et s restantes
        self.blood = self.night_r = self.night_hit = self.night_acc = 0.0
        self.stack = 0                         # nuées lancées depuis la dernière triple
        self.waves: list[dict] = []            # vagues suivantes d'une nuée triple
        self.prey: int | None = None           # régiment allié mordu par le sort en cours de lancement

    def modify(self, power: float) -> None:
        super().modify(power)
        self.hero.mods.add(SOURCE, Stat.LIFESTEAL, mult=power if power > 1.0 else 0.0)

    @property
    def might(self) -> float:
        """Ce qui multiplie ses sorts : l'heure et le sang bu."""
        return self.power * (1.0 + self.fury)

    @property
    def fury_bonus(self) -> float:
        return FURY + FURY_STEP * self.hero.ranks.get(FURY_TALENT, 0)

    def blocks_cast(self) -> bool:
        return self.flying

    def pick(self, world, owner: int, sp: SpellDef, x: float, y: float, reg: int | None) -> bool:
        if sp.id != "dracula_bite":
            return True
        self.prey = reg
        if reg is not None:
            return world.ally_in_reach(reg, *world.hero_position(owner), sp.range + ALLY_SLACK)
        return len(world.monsters_near(x, y, sp.radius)) > 0

    def _drink(self, world, owner: int, taken: float, share: float, cap: float = HEAL_CAP) -> None:
        world.heal_hero(owner, min(taken * share, cap * self.hero.hp_max))

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        k = play.power * self.might
        if play.mode == "swarm":
            ux, uy, _ = aim_dir(pos, x, y)
            self.stack = (self.stack + 1) % SWARM_EVERY
            shot = {"dir": (ux, uy), "sp": sp, "hit": at(SWARM_HIT, level) * play.power,
                    "bleed": at(BLEED_DPS, level) * play.power}
            if self.stack:
                self._swarm(world, owner, shot, SWARM_HEAL)
                return
            self.waves = [{**shot, "n": i, "heal": part, "left": i * TRIPLE_GAP}
                          for i, part in enumerate(TRIPLE_HEAL)][1:]
            self._swarm(world, owner, shot, TRIPLE_HEAL[0], 1)
        elif play.mode == "bat":
            self.bat, self.rise_r, self.flying = BAT_TIME, sp.radius, True
            self.hero.mods.add(BAT_SOURCE, Stat.MOVE_SPEED, mult=BAT_SPEED)
            world.refresh_hero(owner)
            world.hold_hero(owner, lock=False, air=True)
            world.replan_hero(owner)
            self.fx(world, owner, "bat", pos, 0, pos, dur=BAT_TIME)
        elif play.mode == "bite" and self.prey is not None:
            to = world.bleed_reg(self.prey, ALLY_COST)
            world.heal_hero(owner, ALLY_HEAL * max(0.0, self.hero.hp_max - world.hp[world.hero_unit(owner)]))
            self.fury, self.fury_t = self.fury_bonus, FURY_TIME
            self.hero.mods.remove(FURY_SOURCE)                # relancé avant la fin : ne s'additionne pas
            self.hero.mods.add(FURY_SOURCE, Stat.ATTACK, mult=1.0 + self.fury)
            world.refresh_hero(owner)
            self.fx(world, owner, "drain", to, 0, pos, dur=FURY_TIME, reg=self.prey)
        elif play.mode == "bite":
            units = world.monsters_near(x, y, sp.radius)
            u = units[[int(world.hp[units].argmax())]]
            self._drink(world, owner, self.strike(world, owner, u, at(BITE_HIT, level) * k), BITE_HEAL)
            self.fx(world, owner, "fang", (world.x[u[0]], world.y[u[0]]), 0, pos)
        elif play.mode == "night":
            self.blood = NIGHT_TIME
            self.night_r, self.night_hit, self.night_acc = sp.radius, at(NIGHT_HIT, level) * play.power, 0.0
            self.fx(world, owner, "blood", pos, 0, pos, dur=NIGHT_TIME, ring=round(sp.radius))

    def _swarm(self, world, owner: int, shot: dict, heal: float, wave: int = 0) -> None:
        """Une vague de chauves-souris, de là où il se trouve ; `wave` : 1 à 3 pour une nuée triple."""
        pos, sp, (ux, uy) = world.hero_position(owner), shot["sp"], shot["dir"]
        units = world.monsters_in_cone(*pos, ux, uy, sp.radius, SWARM_HALF)
        self._drink(world, owner, self.strike(world, owner, units, shot["hit"] * self.might), heal)
        has = self.hero.ranks
        if has.get(GUST_TALENT):
            world.knock_units(*pos, units, GUST_PUSH)
        if has.get(NUMB_TALENT):
            world.slow_units(units, NUMB_SLOW, NUMB_TIME)
        if has.get(BLEED_TALENT):
            world.ignite_units(owner, units, shot["bleed"] * self.might, BLEED_TIME)
        self.fx(world, owner, "swarm", (pos[0] + ux * sp.radius, pos[1] + uy * sp.radius), 0, pos,
                len=round(sp.radius), half=round(SWARM_HALF, 3), slow=NUMB_TIME if has.get(NUMB_TALENT) else 0,
                bleed=BLEED_TIME if has.get(BLEED_TALENT) else 0, wave=wave)

    def on_kills(self, world, owner: int, units) -> None:
        up = units[world.vamp_rng.random(len(units)) < VAMP_CHANCE]
        world.raise_vampires(owner, up, VAMP_TIME, VAMP_ATK, VAMP_TOUGH)

    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        super().on_tick(world, owner, dt, alive)
        if not alive:
            return
        for shot in self.waves:
            shot["left"] -= dt
        while self.waves and self.waves[0]["left"] <= 1e-9:
            shot = self.waves.pop(0)
            self._swarm(world, owner, shot, shot["heal"], shot["n"] + 1)
        if self.fury_t > 0:
            self.fury_t -= dt
            if self.fury_t <= 1e-9:
                self._calm(world, owner)
        if self.glide is not None:
            self._glide(world, owner, dt)
        elif self.bat > 0:
            self.bat -= dt
            if self.bat <= 1e-9:
                self._land(world, owner)
        if self.blood > 0:
            self.blood = max(0.0, self.blood - dt)
            self.night_acc += dt
            if self.night_acc >= 0.5 - 1e-9:
                self.night_acc -= 0.5
                units = world.monsters_near(*world.hero_position(owner), self.night_r)
                taken = self.strike(world, owner, units, self.night_hit * self.might)
                world.slow_units(units, NIGHT_SLOW, 0.7)
                self._drink(world, owner, taken, NIGHT_HEAL, cap=0.03)

    def _calm(self, world, owner: int) -> None:
        self.fury = self.fury_t = 0.0
        self.hero.mods.remove(FURY_SOURCE)
        world.refresh_hero(owner)

    def _land(self, world, owner: int) -> None:
        """Fin du vol : il reprend forme ici, ou plane d'abord vers le terrain libre le plus proche."""
        self.bat = 0.0
        x, y = world.hero_position(owner)
        if not world.over_perch(x, y):
            self._rise(world, owner, x, y)
            return
        bx, by = world.nearest_ground(x, y)
        d = math.hypot(bx - x, by - y)
        self.glide = {"from": (x, y), "to": (bx, by), "t": 0.0, "dur": max(0.1, d / GLIDE_SPEED),
                      "face": math.atan2(by - y, bx - x)}
        world.stop_hero(owner, bx, by)
        world.hold_hero(owner, lock=True, air=True)
        self.fx(world, owner, "bat", (bx, by), 0, (x, y), dur=round(self.glide["dur"], 2))

    def _glide(self, world, owner: int, dt: float) -> None:
        g = self.glide
        g["t"] += dt
        k = min(1.0, g["t"] / g["dur"])
        (ax, ay), (bx, by) = g["from"], g["to"]
        world.carry_hero(owner, ax + (bx - ax) * k, ay + (by - ay) * k, g["face"])
        if k >= 1.0:
            self._rise(world, owner, bx, by)

    def _rise(self, world, owner: int, x: float, y: float) -> None:
        self._settle(world, owner)
        r = int(world.hero_reg[owner])
        # le centre du bloc devance le héros en vol : on le ramène sous lui, sinon il repart à pied d'au-delà du rocher
        world.carry_hero(owner, x, y, float(world.reg_face[r]))
        if math.hypot(world.reg_tx[r] - x, world.reg_ty[r] - y) > ARRIVED:
            world.reg_moving[r] = True
        world.replan_hero(owner)
        units = world.monsters_near(x, y, self.rise_r)
        world.knock_units(x, y, units, RISE_PUSH)
        world.weaken_units(units, WEAK_MULT, WEAK_TIME)
        self.fx(world, owner, "rise", (x, y), self.rise_r, (x, y), weak=WEAK_TIME)

    def _settle(self, world, owner: int) -> None:
        """Il n'est plus une chauve-souris."""
        self.bat, self.glide, self.flying = 0.0, None, False
        self.hero.mods.remove(BAT_SOURCE)
        world.refresh_hero(owner)
        world.hold_hero(owner, lock=False)

    def on_death(self, world, owner: int) -> None:
        if self.flying:
            self._settle(world, owner)
        self.blood = 0.0
        self.waves = []
        self._calm(world, owner)
        super().on_death(world, owner)

    def public_state(self) -> dict:
        left = self.bat if self.glide is None else self.glide["dur"] - self.glide["t"]
        return {**super().public_state(), "bat": round(left, 2), "blood": round(self.blood, 2),
                "fury": round(self.fury_t, 1), "night_r": round(self.night_r)}

    def state_for_client(self) -> dict:
        return {**super().state_for_client(), **self.public_state(), "half": round(SWARM_HALF, 3),
                "bonus": round(100 * self.fury_bonus), "stack": self.stack}


ARRIVED = 16.0          # px : plus loin que ça de son objectif au retour, il continue à pied


def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


DRACULA_SPELLS = (
    _spell("dracula_bats", "Nuée de chauves-souris",
           "Lâche une nuée devant lui : blesse tous les monstres du cône et lui rend une part des PV volés. Tous "
           "les 3 lancers : trois vagues à la suite, qui rendent 10, 20 puis 30 % des PV volés. Des talents la font "
           "repousser, ralentir et saigner.", "swarm",
           mana=35, cooldown=8, radius=280, target="point", range=280),
    _spell("dracula_mist", "Envol nocturne",
           "3 s en chauve-souris : rapide, au-dessus de tout, ignoré des monstres (il ne frappe pas). En reprenant "
           "forme, il repousse les monstres proches, qui subissent 1,5 fois plus de dégâts pendant 10 s.", "bat",
           mana=45, cooldown=18, radius=150),
    _spell("dracula_bite", "Morsure",
           "Sur un monstre : gros dégâts, et 60 % des PV pris le soignent. Sur un régiment allié : lui prend 15 % "
           "de ses PV (sans tuer), rend à Dracula 35 % de ses PV manquants et augmente ses dégâts pendant 10 s "
           "(+10 %, jusqu'à +20 % avec le talent Soif).", "bite",
           mana=45, cooldown=12, radius=70, target="point", range=200),
    _spell("dracula_night", "Nuit sanglante",
           "Pendant 15 s, les monstres proches sont ralentis et se vident de leur sang, qui le soigne. "
           "Aussi forte que l'heure le permet.", "night", mana=110, cooldown=95, radius=210, level=6),
)

N, V, C = "Nuée", "Envol", "Sang"
DRACULA_TALENTS = (
    TalentNode(GUST_TALENT, "Bourrasque", "Nuée de chauves-souris : repousse les monstres ; +5 % de dégâts.", N, 2,
               (SpellBonus("dracula_bats", damage=0.05),)),
    TalentNode("crypte", "Crypte profonde", "+40 de mana max.", N, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode(NUMB_TALENT, "Engourdissement", "Nuée de chauves-souris : ralentit de 40 % pendant 3 s ; +5 % "
               "de dégâts.", N, 5, (SpellBonus("dracula_bats", damage=0.05),), requires=(GUST_TALENT,)),
    TalentNode("crocs_fins", "Petits crocs", "Nuée de chauves-souris : +15 % de dégâts.", N, 5,
               (SpellBonus("dracula_bats", damage=0.15),), ranks=3),
    TalentNode(BLEED_TALENT, "Hémorragie", "Nuée de chauves-souris : fait saigner pendant 4 s ; +5 % de "
               "dégâts.", N, 9, (SpellBonus("dracula_bats", damage=0.05),), requires=(NUMB_TALENT,)),
    TalentNode("envolee", "Longue envolée", "Nuée de chauves-souris : +35 px de longueur, 1 s de recharge en moins.", N,
               13, (SpellBonus("dracula_bats", radius=35, range=35, cooldown=-1),), ranks=2, requires=("crocs_fins",)),
    TalentNode("fleau", "Fléau ailé", "Nuée de chauves-souris : +50 % de dégâts.", N, 17,
               (SpellBonus("dracula_bats", damage=0.50),), requires=(BLEED_TALENT, "envolee")),
    TalentNode("linceul", "Linceul", "Envol nocturne : 2 s de recharge en moins.", V, 2,
               (SpellBonus("dracula_mist", cooldown=-2),), ranks=2),
    TalentNode("cape", "Cape doublée", "+6 d'armure.", V, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("miasme", "Retour fracassant", "Envol nocturne : +20 px de rayon au retour.", V, 5,
               (SpellBonus("dracula_mist", radius=20),), ranks=2, requires=("linceul",)),
    TalentNode("ombre", "Pas d'ombre", "+6 % de vitesse de déplacement.", V, 9,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2, requires=("cape",)),
    TalentNode("voile", "Voile léger", "Envol nocturne : 20 mana en moins.", V, 13,
               (SpellBonus("dracula_mist", mana=-20),), requires=("miasme",)),
    TalentNode("spectre", "Spectre", "Envol nocturne : 4 s de recharge en moins, +40 px de rayon au retour.", V, 17,
               (SpellBonus("dracula_mist", cooldown=-4, radius=40),), requires=("voile", "ombre")),
    TalentNode("sang_noble", "Sang noble", "+8 % de PV max.", C, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode(FURY_TALENT, "Soif", "Morsure : +15 % de dégâts aux monstres ; mordre un allié augmente ses dégâts de "
               "5 % de plus.", C, 2, (SpellBonus("dracula_bite", damage=0.15),), ranks=2),
    TalentNode("sangsue", "Sangsue", "+5 % de vol de vie sur ses coups (la nuit).", C, 5,
               (StatBonus(Stat.LIFESTEAL, flat=0.05),), ranks=2, requires=("sang_noble",)),
    TalentNode("eternite", "Éternité", "Nuit sanglante : +20 % de dégâts.", C, 9,
               (SpellBonus("dracula_night", damage=0.20),), ranks=2, requires=(FURY_TALENT,)),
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
                                          "affaibli le jour. Ses victimes se relèvent parfois en vampires "
                                          "à son service.",
   role="Fort la nuit", mechanic=DraculaMechanic)
