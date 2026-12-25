"""Basile l'Herboriste : un jardinier au grand chapeau de paille, sa besace pleine de graines enchantées (mécaniques
demandées par l'utilisateur, docs/heroes/idees.md).

Le SERVEUR décide de tout ; le client dessine les messages `fx` ci-dessous (client/src/heroes/basilefx.js).
1. Graine de braise (`basile_seed`, puis un `basile_burst` par impact) : elle éclate au point visé puis rebondit tout
   droit, 2 fois de base (3 impacts), +1 par rang du talent HOP_TALENT. Elle passe au-dessus du terrain.
2. Souffle de givre (`basile_frost_cone`) : cône partant du héros ; les monstres pris sont IMMOBILISÉS (ni marche ni
   attaque, World.freeze_units). Un boss est seulement ralenti de moitié.
3. Sève de géant (`basile_grow`) : PV max et PV actuels x 2 pendant GIANT_TIME ; à la fin les deux sont divisés par 2
   (il garde la même part de vie : la sève ne tue ni ne soigne). Pendant ce temps, les sorts 1 et 2 touchent GIANT_ZONE
   fois plus loin et la graine fait GIANT_HIT fois plus de dégâts.
4. Ultime, Halo prismatique (`basile_halo`, puis `basile_halo_end`) : blesse les monstres au contact pendant HALO_TIME
   ou jusqu'à épuisement d'une RÉSERVE de dégâts ; il est INVULNÉRABLE tant que le halo brille. Seuls les PV vraiment
   perdus sont décomptés (rien de gâché sur un rat presque mort) et les plus proches sont servis d'abord.
"""
from __future__ import annotations

import math

import numpy as np

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

# Valeurs (base, par niveau), multipliées par la puissance du sort (talents). Premiers jets : à régler en jouant.
SEED_HIT = (70.0, 8.0)        # dégâts de CHAQUE impact
SEED_SPEED = 520.0            # px/s jusqu'au premier impact
SEED_BOUNCES = 2              # rebonds sans talent
SEED_STEP = 1.7               # distance d'un rebond, en rayons d'impact (< 2 : les zones se touchent, sans trou)
SEED_HOP_TIME = 0.4           # s : durée d'un rebond
FROST_HALF = math.radians(32) # demi-angle du cône
FROST_TIME = 2.5              # s d'immobilisation
FROST_BOSS = 0.5              # un boss n'est que ralenti (x vitesse et attaque)
GIANT_TIME = 10.0             # s
GIANT_HP = 2.0
GIANT_ZONE = 1.6
GIANT_HIT = 1.3
HALO_TIME = 15.0              # s au plus
HALO_BUDGET = (12000.0, 1200.0)   # réserve de dégâts : 18 000 au niveau 6, soit 28 orcs ou 114 gobelins du vrai jeu
HALO_HIT = (50.0, 4.0)        # dégâts par contact...
HALO_EVERY = 0.5              # ... toutes les 0,5 s
HOP_TALENT = "ricochet"
GIANT_SOURCE = "sort:geant"


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


class BasileMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.bursts: list[list[float]] = []        # impacts à venir : [s restantes, x, y, rayon, dégâts]
        self.giant = 0.0                           # s restantes
        self.halo = 0.0                            # s restantes
        self.budget = self.budget_max = 0.0
        self.halo_r = self.halo_hit = 0.0
        self.halo_acc = 0.0

    @property
    def zone(self) -> float:
        return GIANT_ZONE if self.giant > 0 else 1.0

    @property
    def bounces(self) -> int:
        return SEED_BOUNCES + self.hero.ranks.get(HOP_TALENT, 0)

    # ---- lancement
    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        d = math.hypot(x - pos[0], y - pos[1])
        ux, uy = ((x - pos[0]) / d, (y - pos[1]) / d) if d > 1.0 else (1.0, 0.0)
        r = sp.radius * self.zone
        if play.mode == "seed":
            dmg = at(SEED_HIT, level) * play.power * (GIANT_HIT if self.giant > 0 else 1.0)
            hops, t = [], max(0.15, d / SEED_SPEED)
            for i in range(self.bounces + 1):
                hx, hy = x + ux * r * SEED_STEP * i, y + uy * r * SEED_STEP * i
                if i and not (0 <= hx < world.w and 0 <= hy < world.h):
                    break                                     # sortie de la carte : perdue
                self.bursts.append([t, hx, hy, r, dmg])
                hops.append([round(hx), round(hy), round(t, 2)])
                t += SEED_HOP_TIME
            self._fx(world, owner, "basile_seed", (x, y), 0, pos, hops=hops)
        elif play.mode == "frost":
            units = world.monsters_in_cone(*pos, ux, uy, r, FROST_HALF)
            secs = FROST_TIME * play.power
            stuck = world.freeze_units(units, secs, FROST_BOSS)
            self._fx(world, owner, "basile_frost_cone", (pos[0] + ux * r, pos[1] + uy * r), r, pos,
                     half=round(FROST_HALF, 3), dur=round(secs, 2), ids=[int(u) for u in stuck])
        elif play.mode == "giant":
            fresh = self.giant <= 0
            self.giant = GIANT_TIME * play.power
            if fresh:
                self.hero.mods.add(GIANT_SOURCE, Stat.HP, mult=GIANT_HP)
                world.refresh_hero(owner, hp_mult=GIANT_HP)
            self._fx(world, owner, "basile_grow", pos, 0, pos, dur=round(self.giant, 2))
        elif play.mode == "halo":
            self.halo, self.halo_acc = HALO_TIME, 0.0
            world.shield_hero(owner, True)
            self.budget = self.budget_max = at(HALO_BUDGET, level) * play.power
            self.halo_r, self.halo_hit = sp.radius, at(HALO_HIT, level)
            self._fx(world, owner, "basile_halo", pos, 0, pos, dur=HALO_TIME, ring=round(sp.radius))

    def _fx(self, world, owner: int, kind: str, to, r: float, src, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(to[0]), "y": round(to[1]),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": 0, **extra})

    # ---- à chaque pas
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        if self.bursts:                                       # une graine lancée éclate même si Basile est tombé
            for b in self.bursts:
                b[0] -= dt
            for _, x, y, r, dmg in [b for b in self.bursts if b[0] <= 1e-9]:
                world.hit_units(owner, world.monsters_near(x, y, r), dmg)
                self._fx(world, owner, "basile_burst", (x, y), r, (x, y))
            self.bursts = [b for b in self.bursts if b[0] > 1e-9]
        if not alive:
            return
        if self.giant > 0:
            self.giant -= dt
            if self.giant <= 1e-9:
                self._shrink(world, owner, 1.0 / GIANT_HP)
        if self.halo > 0:
            self._shine(world, owner, dt)

    def _shrink(self, world, owner: int, hp_mult: float) -> None:
        self.giant = 0.0
        self.hero.mods.remove(GIANT_SOURCE)
        world.refresh_hero(owner, hp_mult=hp_mult)

    def _shine(self, world, owner: int, dt: float) -> None:
        self.halo -= dt
        self.halo_acc += dt
        if self.halo_acc >= HALO_EVERY - 1e-9:
            self.halo_acc -= HALO_EVERY
            x, y = world.hero_position(owner)
            units = world.monsters_near(x, y, self.halo_r)
            units = units[np.argsort(np.hypot(world.x[units] - x, world.y[units] - y), kind="stable")]
            # PV que chacun peut encore perdre (les dégâts de sorts déjà comptés pour ce pas sont retirés)
            left = np.maximum(0.0, (world.hp[units] / world.u_taken[units] - world.spell_dmg[units])
                              / world.forge.force(owner))
            hit = np.minimum(self.halo_hit, left)
            before = np.cumsum(hit) - hit
            hit = np.minimum(hit, np.maximum(0.0, self.budget - before))
            world.hit_units(owner, units[hit > 0], hit[hit > 0])
            self.budget -= float(hit.sum())
        if self.halo <= 1e-9 or self.budget <= 1e-6:
            self._dim(world, owner)

    def _dim(self, world, owner: int) -> None:
        world.shield_hero(owner, False)
        spent = self.budget <= 1e-6
        self.halo = self.budget = 0.0
        pos = world.hero_position(owner)
        if pos is not None:
            self._fx(world, owner, "basile_halo_end", pos, 0, pos, spent=int(spent))

    def on_death(self, world, owner: int) -> None:
        if self.giant > 0:
            self._shrink(world, owner, 1.0)
        self.halo = self.budget = 0.0

    def state_for_client(self) -> dict:
        return {"kind": "basile", "giant": round(self.giant, 2), "zone": self.zone, "bounces": self.bounces,
                "step": SEED_STEP, "half": round(FROST_HALF, 3), "halo": round(self.halo, 2),
                "halo_r": round(self.halo_r),
                "halo_left": round(self.budget / self.budget_max, 3) if self.halo > 0 else 0.0}


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


BASILE_SPELLS = (
    _spell("basile_ember", "Graine de braise",
           "Lance une graine qui explose au point visé puis rebondit deux fois tout droit : trois explosions de zone.",
           "seed", mana=35, cooldown=8, radius=70, target="point", range=420),
    _spell("basile_frost", "Souffle de givre",
           "Souffle un cône de givre : les monstres pris sont immobilisés 2,5 s (un boss est ralenti).", "frost",
           mana=45, cooldown=14, radius=240, target="point", range=240),
    _spell("basile_giant", "Sève de géant",
           "Grandit pendant 10 s : PV max et actuels doublés, graine et givre touchent bien plus large, et la graine "
           "fait 30 % de dégâts en plus.", "giant", mana=60, cooldown=35, radius=60),
    _spell("basile_prism", "Halo prismatique",
           "S'entoure d'une lumière arc-en-ciel : invulnérable, il blesse les monstres au contact, pendant 15 s ou "
           "jusqu'à épuisement de sa réserve de dégâts.", "halo", mana=110, cooldown=90, radius=60, level=6),
)

B, G, S = "Braise", "Givre", "Sève"
BASILE_TALENTS = (
    # Braise : la graine
    TalentNode("piment", "Graines pimentées", "Graine de braise : +15 % de dégâts.", B, 2,
               (SpellBonus("basile_ember", damage=0.15),), ranks=3),
    TalentNode("besace", "Grande besace", "+40 de mana max.", B, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode(HOP_TALENT, "Ricochet", "Graine de braise : un rebond de plus.", B, 5,
               (SpellBonus("basile_ember", mana=3),), ranks=2, requires=("piment",)),
    TalentNode("infusion", "Infusion", "+1,5 mana régénéré par seconde.", B, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("besace",)),
    TalentNode("semis", "Semis rapide", "Graine de braise : 2 s de recharge en moins, +60 px de portée.", B, 13,
               (SpellBonus("basile_ember", cooldown=-2, range=60),), requires=(HOP_TALENT,)),
    TalentNode("incendie", "Feu de brousse", "Graine de braise : +50 % de dégâts, +15 px de zone.", B, 17,
               (SpellBonus("basile_ember", damage=0.50, radius=15),), requires=("semis", "infusion")),
    # Givre : le cône
    TalentNode("bourrasque", "Bourrasque", "Souffle de givre : +30 px de longueur.", G, 2,
               (SpellBonus("basile_frost", radius=30, range=30),), ranks=3),
    TalentNode("bottes", "Bottes de jardin", "+6 % de vitesse de déplacement.", G, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode("gelee", "Gelée tardive", "Souffle de givre : +0,5 s d'immobilisation.", G, 5,
               (SpellBonus("basile_frost", damage=0.20),), ranks=3, requires=("bourrasque",)),
    TalentNode("ecorce", "Peau d'écorce", "+6 d'armure.", G, 9, (StatBonus(Stat.ARMOR, flat=6),), ranks=2,
               requires=("bottes",)),
    TalentNode("hiver", "Hiver précoce", "Souffle de givre : 3 s de recharge en moins, 10 mana en moins.", G, 13,
               (SpellBonus("basile_frost", cooldown=-3, mana=-10),), requires=("gelee",)),
    TalentNode("permafrost", "Terre gelée", "Souffle de givre : +60 px de longueur, +1 s d'immobilisation.", G, 17,
               (SpellBonus("basile_frost", radius=60, range=60, damage=0.40),), requires=("hiver", "ecorce")),
    # Sève : le géant et le halo
    TalentNode("robuste", "Robuste", "+8 % de PV max.", S, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("tisane", "Tisane", "+2 PV régénérés par seconde.", S, 2, (StatBonus(Stat.HP_REGEN, flat=2),), ranks=2),
    TalentNode("engrais", "Engrais", "Sève de géant : +1 s de durée, 3 s de recharge en moins.", S, 5,
               (SpellBonus("basile_giant", damage=0.10, cooldown=-3),), ranks=2, requires=("robuste",)),
    TalentNode("prisme", "Prisme", "Halo prismatique : +20 % de réserve de dégâts.", S, 9,
               (SpellBonus("basile_prism", damage=0.20),), ranks=2, requires=("tisane",)),
    TalentNode("racines", "Racines profondes", "Sève de géant : +2 s de durée, 20 mana en moins.", S, 13,
               (SpellBonus("basile_giant", damage=0.20, mana=-20),), requires=("engrais",)),
    TalentNode("floraison", "Grande floraison", "Halo prismatique : +40 % de réserve, +15 px de contact, 20 s de "
               "recharge en moins.", S, 17, (SpellBonus("basile_prism", damage=0.40, radius=15, cooldown=-20),),
               requires=("racines", "prisme")),
)

BASILE = HeroDef("basile", "Basile", Stats({
    Stat.HP: (900.0, 58.0),
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (26.0, 2.2),
    Stat.ARMOR: (10.0, 1.5),
    Stat.MOVE_SPEED: 98.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (220.0, 12.0),
    Stat.MANA_REGEN: (3.5, 0.25),
}), BASILE_SPELLS, BASILE_TALENTS, desc="Un herboriste et ses graines enchantées : braise qui rebondit, souffle qui "
                                        "gèle, sève qui le rend géant, halo qui brûle au contact.",
   role="Contrôle / zone", mechanic=BasileMechanic)
