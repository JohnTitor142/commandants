"""Drake : un grand dragon, large comme un régiment (idée de l'utilisateur, docs/heroes/idees.md).

Particularité : il VOLE (`HeroDef.flies`). Rochers, forêts, palissades et régiments ne l'arrêtent jamais ; en passant au
ras des rangs il les désorganise un peu (`World._ruffle` : chaque soldat est poussé d'un ou deux pas, puis reprend sa
place). Il ne fait pas mur : les monstres passent dessous.
Son ENDURANCE de vol (`stamina`, WING_TIME s) s'épuise au-dessus des obstacles, où la horde ne l'atteint pas ; vide, il
plane jusqu'au terrain libre le plus proche. Elle remonte dès qu'il en est sorti. L'Envol n'en consomme pas en l'air.

Le SERVEUR décide de tout (comme pour le Gambler) ; le client ne fait que dessiner les messages `fx` ci-dessous.
1. Boule de feu (`drake_trail`) : elle file du dragon au point visé, blesse ce qu'elle traverse et laisse une traînée
   de feu au sol qui brûle les monstres qui s'y trouvent pendant FIRE_TIME.
2. Cri de dragon (`drake_cry`) : ralentit la marche ET les attaques des monstres autour ; le talent EMBER_TALENT les
   enflamme en plus (dégâts sur la durée, même s'ils s'éloignent).
3. Envol (`drake_flight` puis `drake_land`) : il file dans les airs, hors d'atteinte, et s'écrase au point visé :
   gros dégâts, monstres projetés (sauf les boss), rangs alliés bousculés.
4. Ultime, Artillerie volcanique (`drake_breath` puis des `drake_meteor`) : il crache vers le ciel pendant BREATH_TIME,
   cloué sur place (un ordre reçu attend la fin), puis des météorites tombent au hasard sur la zone pendant RAIN_TIME.
   Tué pendant qu'il crache, il ne lance rien ; tué ensuite, la pluie continue.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

# Valeurs (base, par niveau), multipliées par la puissance du sort (talents). Premiers jets : à régler en jouant.
FIRE_HIT = (60.0, 7.0)        # dégâts de la boule au passage
FIRE_DPS = (30.0, 3.0)        # dégâts par seconde du sol en feu
FIRE_TIME = 5.0               # s : durée du feu au sol
FIRE_SPEED = 700.0            # px/s : vitesse de la boule
FIRE_EVERY = 4                # pas entre deux brûlures du sol
CRY_SLOW = 0.5                # x vitesse de marche et d'attaque
CRY_TIME = 5.0                # s
EMBER_DPS = (22.0, 3.0)       # cri embrasé (talent) : dégâts par seconde...
EMBER_TIME = 4.0              # ... pendant ce temps
FLY_SPEED = 420.0             # px/s (il marche à ~75)
WING_TIME = 8.0               # s : endurance au-dessus des obstacles (à ~75 px/s : 600 px)
WING_REST = 1.0               # s d'endurance rendues par seconde hors des obstacles
LAND_HIT = (220.0, 22.0)      # dégâts à l'atterrissage
LAND_KNOCK = 90.0             # px : projection des monstres
LAND_SHOVE = 24.0             # px : bousculade des soldats alliés
BREATH_TIME = 3.0             # s : il crache vers le ciel
RAIN_TIME = 15.0              # s : durée de la pluie
METEORS = 50                  # météorites en tout
METEOR_FALL = 0.8             # s : chute annoncée au sol
METEOR_R = 70.0               # px
METEOR_HIT = (130.0, 11.0)
LAVA_TIME = 3.0               # s : feu laissé par chaque météorite (talent LAVA_TALENT)
EMBER_TALENT = "cri_embrase"
LAVA_TALENT = "lave"


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


@dataclass
class Fire:
    """Feu au sol : segment A -> B de rayon r. La boule avance de A vers B (`head` px parcourus sur `length`)."""
    ax: float
    ay: float
    bx: float
    by: float
    r: float
    dps: float
    left: float                                    # s de feu restantes une fois la boule arrivée
    hit: float = 0.0                               # dégâts de la boule au passage
    head: float = 0.0
    struck: set[int] = field(default_factory=set)  # déjà touchés par la boule

    @property
    def length(self) -> float:
        return math.hypot(self.bx - self.ax, self.by - self.ay)

    def tip(self) -> tuple[float, float]:
        k = self.head / self.length if self.length > 0 else 1.0
        return self.ax + (self.bx - self.ax) * k, self.ay + (self.by - self.ay) * k


@dataclass
class Rain:
    x: float
    y: float
    r: float
    power: float
    level: int
    lava: bool
    breath: float = BREATH_TIME                    # s avant la première météorite
    age: float = 0.0
    sent: int = 0


class DrakeMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.fires: list[Fire] = []
        self.rains: list[Rain] = []
        self.falling: list[tuple[float, float, float, Rain]] = []   # (s avant l'impact, x, y, pluie)
        self.flight: dict | None = None
        self.stamina = WING_TIME
        self.over = False                          # au-dessus d'un obstacle : l'endurance baisse
        self.rng: random.Random | None = None      # tirage à part : ne change rien aux autres tirages de la partie
        self.steps = 0

    @property
    def breathing(self) -> bool:
        return any(r.breath > 0 for r in self.rains)

    def blocks_cast(self) -> bool:
        return self.flight is not None or self.breathing

    # ---- lancement
    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        if play.mode == "fire":
            f = Fire(*pos, x, y, sp.radius, at(FIRE_DPS, level) * play.power, FIRE_TIME,
                     at(FIRE_HIT, level) * play.power)
            self.fires.append(f)
            self._fx(world, owner, "drake_trail", x, y, sp.radius, pos, dur=round(f.length / FIRE_SPEED, 2),
                     burn=FIRE_TIME)
        elif play.mode == "cry":
            units = world.monsters_near(*pos, sp.radius)
            ember = self.hero.ranks.get(EMBER_TALENT, 0) > 0
            world.slow_units(units, max(0.2, CRY_SLOW / play.power), CRY_TIME)
            if ember:
                world.ignite_units(owner, units, at(EMBER_DPS, level) * play.power, EMBER_TIME)
            self._fx(world, owner, "drake_cry", *pos, sp.radius, pos, dur=CRY_TIME, ember=EMBER_TIME if ember else 0)
        elif play.mode == "flight":
            d = math.hypot(x - pos[0], y - pos[1])
            face = math.atan2(y - pos[1], x - pos[0]) if d > 1 else 0.0
            self.flight = {"from": pos, "to": (x, y), "t": 0.0, "dur": max(0.4, d / FLY_SPEED), "face": face,
                           "r": sp.radius, "dmg": at(LAND_HIT, level) * play.power}
            world.stop_hero(owner, x, y)
            world.hold_hero(owner, lock=True, air=True)
            self._fx(world, owner, "drake_flight", x, y, sp.radius, pos, dur=round(self.flight["dur"], 2))
        elif play.mode == "rain":
            self.rains.append(Rain(x, y, sp.radius, play.power, level, self.hero.ranks.get(LAVA_TALENT, 0) > 0))
            world.stop_hero(owner, *pos)
            world.hold_hero(owner, lock=True, mute=True)
            self._fx(world, owner, "drake_breath", x, y, sp.radius, pos, dur=BREATH_TIME, rain=RAIN_TIME)

    def _fx(self, world, owner: int, kind: str, x: float, y: float, r: float, src, delay: float = 0,
            **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(x), "y": round(y),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": delay, **extra})

    # ---- à chaque pas
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        if self.rng is None:
            self.rng = random.Random(world.s.seed * 6151 + owner * 7907 + 29)
        self.steps += 1
        if self.flight is not None and alive:
            self._fly(world, owner, dt)
        elif alive:
            self._tire(world, owner, dt)
        if self.fires:
            self._burn(world, owner, dt)
        if self.rains or self.falling:
            self._rain(world, owner, dt)

    def on_death(self, world, owner: int) -> None:
        self.flight = None
        self.stamina, self.over = WING_TIME, False
        self.rains = [r for r in self.rains if r.breath <= 0]
        world.hold_hero(owner, lock=False)

    def _tire(self, world, owner: int, dt: float) -> None:
        """Endurance de vol ; vide, il plane vers le terrain libre le plus proche (après son souffle, s'il crache)."""
        x, y = world.hero_position(owner)
        self.over = world.over_perch(x, y)
        if not self.over:
            self.stamina = min(WING_TIME, self.stamina + WING_REST * dt)
            return
        self.stamina = max(0.0, self.stamina - dt)
        if self.stamina > 0 or self.breathing:
            return
        bx, by = world.nearest_ground(x, y)
        d = math.hypot(bx - x, by - y)
        self.flight = {"from": (x, y), "to": (bx, by), "t": 0.0, "dur": max(0.3, d / FLY_SPEED),
                       "face": math.atan2(by - y, bx - x), "glide": True}
        world.stop_hero(owner, bx, by)
        world.hold_hero(owner, lock=True)                     # il plane : pas intouchable, contrairement à l'Envol
        self._fx(world, owner, "drake_flight", bx, by, 0, (x, y), dur=round(self.flight["dur"], 2), low=1)
        world.notify(owner, "Votre Drake est à bout de souffle : il se pose hors de l'obstacle")

    def _fly(self, world, owner: int, dt: float) -> None:
        f = self.flight
        f["t"] += dt
        k = min(1.0, f["t"] / f["dur"])
        (ax, ay), (bx, by) = f["from"], f["to"]
        world.carry_hero(owner, ax + (bx - ax) * k, ay + (by - ay) * k, f["face"])
        if k < 1.0:
            return
        self.flight = None
        world.hold_hero(owner, lock=False)
        if f.get("glide"):                                   # à bout de souffle : il se pose, sans fracas
            self.over = False
            return
        units = world.monsters_near(bx, by, f["r"])
        world.hit_units(owner, units, f["dmg"])
        world.knock_units(bx, by, units, LAND_KNOCK)
        world.knock_units(bx, by, world.troops_near(bx, by, f["r"]), LAND_SHOVE)
        self._fx(world, owner, "drake_land", bx, by, f["r"], (bx, by))

    def _burn(self, world, owner: int, dt: float) -> None:
        for f in self.fires:
            if f.head < f.length:                             # la boule file : elle frappe une fois ce qu'elle croise
                x0, y0 = f.tip()
                f.head = min(f.length, f.head + FIRE_SPEED * dt)
                new = [int(u) for u in world.monsters_along(x0, y0, *f.tip(), f.r) if int(u) not in f.struck]
                f.struck.update(new)
                if new:
                    world.hit_units(owner, new, f.hit)
            else:
                f.left -= dt
            if self.steps % FIRE_EVERY == 0 and f.left > 0:   # le sol brûle là où elle est passée
                world.hit_units(owner, world.monsters_along(f.ax, f.ay, *f.tip(), f.r), f.dps * dt * FIRE_EVERY)
        self.fires = [f for f in self.fires if f.left > 0]

    def _rain(self, world, owner: int, dt: float) -> None:
        for r in self.rains:
            if r.breath > 0:
                r.breath -= dt
                if r.breath <= 1e-9:
                    r.breath = 0.0
                    world.hold_hero(owner, lock=False)
                continue
            r.age += dt
            while r.sent < METEORS and r.age >= r.sent * RAIN_TIME / METEORS:
                r.sent += 1
                a, d = self.rng.uniform(0, 2 * math.pi), r.r * math.sqrt(self.rng.random())   # uniforme sur le disque
                mx = min(max(r.x + math.cos(a) * d, 0.0), world.w - 1.0)
                my = min(max(r.y + math.sin(a) * d, 0.0), world.h - 1.0)
                self.falling.append((METEOR_FALL, mx, my, r))
                self._fx(world, owner, "drake_meteor", mx, my, METEOR_R, (mx, my), delay=METEOR_FALL,
                         burn=LAVA_TIME if r.lava else 0)
        self.rains = [r for r in self.rains if r.sent < METEORS]
        due = [m for m in self.falling if m[0] <= dt]
        self.falling = [(t - dt, *rest) for t, *rest in self.falling if t > dt]
        for _, x, y, r in due:
            world.hit_units(owner, world.monsters_near(x, y, METEOR_R), at(METEOR_HIT, r.level) * r.power)
            if r.lava:
                self.fires.append(Fire(x, y, x, y, METEOR_R * 0.7, at(FIRE_DPS, r.level), LAVA_TIME))

    def state_for_client(self) -> dict:
        return {"kind": "drake", "busy": self.blocks_cast(), "wing": round(self.stamina, 2), "wing_max": WING_TIME,
                "wing_rate": 0 if self.flight is not None else -1 if self.over else WING_REST}


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "point", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


DRAKE_SPELLS = (
    _spell("drake_fire", "Boule de feu",
           "Crache une boule de feu qui blesse tout sur son passage et laisse le sol en feu pendant 5 s.", "fire",
           mana=40, cooldown=9, radius=45, range=420),
    _spell("drake_roar", "Cri de dragon",
           "Terrifie les monstres autour : marche et attaques deux fois plus lentes pendant 5 s.", "cry",
           mana=45, cooldown=18, radius=300, target="none"),
    _spell("drake_soar", "Envol du dragon",
           "S'envole hors d'atteinte et s'écrase au point visé : gros dégâts, monstres projetés.", "flight",
           mana=60, cooldown=16, radius=130, range=700),
    _spell("drake_ultimate", "Artillerie volcanique",
           "Crache vers le ciel pendant 3 s sans pouvoir bouger, puis des météorites tombent au hasard sur une large "
           "zone pendant 15 s.", "rain", mana=130, cooldown=100, radius=320, range=900, level=6),
)

F, R, W = "Feu", "Rugissement", "Ciel"
DRAKE_TALENTS = (
    # Feu : la boule et l'artillerie
    TalentNode("braises", "Braises", "Boule de feu : +12 % de dégâts (boule et sol).", F, 2,
               (SpellBonus("drake_fire", damage=0.12),), ranks=3),
    TalentNode("foyer", "Foyer intérieur", "+40 de mana max.", F, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("trainee", "Longue traînée", "Boule de feu : +80 px de portée, +8 px de largeur.", F, 5,
               (SpellBonus("drake_fire", range=80, radius=8),), ranks=2, requires=("braises",)),
    TalentNode("souffle", "Souffle profond", "+1,5 mana régénéré par seconde.", F, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("foyer",)),
    TalentNode("fournaise", "Fournaise", "Boule de feu : +40 % de dégâts, 2 s de recharge en moins.", F, 13,
               (SpellBonus("drake_fire", damage=0.40, cooldown=-2),), requires=("trainee",)),
    TalentNode(LAVA_TALENT, "Pluie de lave", "Artillerie volcanique : +25 % de dégâts, chaque météorite laisse le sol "
               "en feu pendant 3 s.", F, 17, (SpellBonus("drake_ultimate", damage=0.25),),
               requires=("fournaise", "souffle")),
    # Rugissement : le cri et la résistance
    TalentNode("ecailles", "Écailles", "+6 d'armure.", R, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("poumons", "Gros poumons", "Cri de dragon : +40 px de zone.", R, 2,
               (SpellBonus("drake_roar", radius=40),), ranks=2),
    TalentNode(EMBER_TALENT, "Cri embrasé", "Cri de dragon : enflamme les monstres autour (dégâts pendant 4 s).", R, 5,
               (SpellBonus("drake_roar", mana=5),), requires=("poumons",)),
    TalentNode("colosse", "Grand dragon", "+10 % de PV max.", R, 9, (StatBonus(Stat.HP, mult=0.10),), ranks=2,
               requires=("ecailles",)),
    TalentNode("terreur", "Terreur", "Cri de dragon : effet +25 % (ralentit et brûle plus fort).", R, 13,
               (SpellBonus("drake_roar", damage=0.25),), ranks=2, requires=(EMBER_TALENT,)),
    TalentNode("roi", "Roi des dragons", "Cri de dragon : 6 s de recharge en moins, +60 px de zone.", R, 17,
               (SpellBonus("drake_roar", cooldown=-6, radius=60),), requires=("terreur", "colosse")),
    # Ciel : le vol et les griffes
    TalentNode("griffes", "Griffes", "+8 % d'attaque.", W, 2, (StatBonus(Stat.ATTACK, mult=0.08),), ranks=3),
    TalentNode("ailes", "Grandes ailes", "+6 % de vitesse de déplacement.", W, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode("pique", "Piqué", "Envol : +15 % de dégâts, 1,5 s de recharge en moins.", W, 5,
               (SpellBonus("drake_soar", damage=0.15, cooldown=-1.5),), ranks=2, requires=("griffes",)),
    TalentNode("altitude", "Haute altitude", "Envol : +120 px de portée.", W, 9,
               (SpellBonus("drake_soar", range=120),), ranks=2, requires=("ailes",)),
    TalentNode("fracas", "Fracas", "Envol : +30 px de zone, +30 % de dégâts.", W, 13,
               (SpellBonus("drake_soar", radius=30, damage=0.30),), requires=("pique",)),
    TalentNode("volcan", "Cœur du volcan", "Artillerie volcanique : 25 s de recharge en moins, +60 px de zone, "
               "+25 % de dégâts.", W, 17, (SpellBonus("drake_ultimate", cooldown=-25, radius=60, damage=0.25),),
               requires=("fracas", "altitude")),
)

DRAKE = HeroDef("drake", "Drake", Stats({
    Stat.HP: (1100.0, 70.0),           # le plus gros héros : il encaisse, mais il attire tout ce qui passe dessous
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (38.0, 3.0),
    Stat.ARMOR: (12.0, 1.5),
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 60.0,                  # griffes et gueule : plus d'allonge qu'un homme
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (220.0, 12.0),
    Stat.MANA_REGEN: (3.5, 0.25),
}), DRAKE_SPELLS, DRAKE_TALENTS, desc="Un dragon large comme un régiment : il survole rochers et troupes, enflamme le "
                                      "sol, terrifie la horde et fait pleuvoir des météorites.",
   role="Dégâts de zone", mechanic=DrakeMechanic, flies=True)
