"""Le Paladin : le gardien qui tient la ligne (fiche docs/heroes/FICHES_REWORK.md § 2). Il remplace le héros de base,
dont il garde l'identifiant `socle` (comptes, réglages, commandants IA).

Il prend les coups à la place des autres, et ce qu'il encaisse devient sa force : la FERVEUR (0 à 100) monte avec les
dégâts subis, deux fois plus vite pour ceux pris à la place d'un allié. À BLESS_COST ou plus, son prochain sort (sauf
l'ultime) la dépense et part en version BÉNIE ; `hero_input {op: 1, on: 0|1}` permet de la garder.

Le SERVEUR décide de tout ; le client dessine les messages `fx` ci-dessous (client/src/heroes/paladinfx.js) :
1. Coup de bouclier (`paladin_shove`) : cône ; dégâts, recul, et les monstres touchés viennent sur LUI
   (World.taunt_units). Béni : cône deux fois plus large, étourdis. Talent `rebond` : `paladin_ricochet`.
2. Serment (`paladin_link`, puis `paladin_unlink`) : une part des dégâts d'un régiment allié va au Paladin, réduite par
   son armure (`on_loss`). Béni : à la fin, il rend en soins la moitié de ce qu'il a pris par le lien.
3. Mur de lumière (`paladin_light`) : barrière qui arrête les monstres au sol (World.light_walls).
4. Dernier rempart (`paladin_stand`, puis `paladin_dawn`) : immobile et immortel, il protège les régiments autour de
   lui, puis rend tout d'un coup.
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
FERVOR_MAX = 100.0
FERVOR_OWN = 100.0            # points pour l'équivalent de TOUS ses PV encaissés...
FERVOR_VOW = 200.0            # ... et pour ceux pris à la place d'un allié
FERVOR_CALM = 8.0             # s sans coup avant qu'elle redescende...
FERVOR_FALL = 5.0             # ... de ce nombre de points par seconde
BLESS_COST = 50.0
SHOVE_HIT = (45.0, 8.0)
SHOVE_HALF = math.radians(40) # demi-angle du cône
SHOVE_KNOCK = 36.0            # px
SHOVE_TAUNT = 4.0             # s
SHOVE_STUN = 1.5              # s (béni)
RICOCHET_HITS, RICOCHET_R = 4, 200.0
VOW_TIME = 8.0
VOW_SHARE = 0.40
VOW_SHARE_2 = 0.25            # chacun, quand il y en a deux (talent)
ALLY_SLACK = 20.0             # px : le régiment a pu bouger entre le clic et le serveur
VOW_BREAK_R = 260.0           # px : au-delà, le lien casse
VOW_MIN_HP = 0.15             # sous cette part de ses PV, il casse aussi
VOW_GIVE_BACK = 0.5           # béni
MARTYR_HEAL = 0.40
WALL_TIME = 6.0
WALL_LEN, WALL_LEN_BLESSED = 180.0, 260.0
WALL_SHELTER, WALL_SHELTER_R = 0.8, 90.0      # béni : dégâts reçus par les soldats à moins de tant de px derrière
WALL_BURN = (40.0, 4.0)       # dégâts/s (talent)
WALL_BURN_R = 34.0            # px devant le mur
WALL_PACE = 14.0              # px/s (talent)
WALL_DRAG = 20.0              # px : tracé plus court = mur posé de face, centré sur le point
STAND_TIME = 8.0
STAND_CUT = 0.40              # part des dégâts épargnée aux régiments...
STAND_PART = 0.5              # ... dont cette part va au Paladin
DAWN_HIT = (150.0, 15.0)      # explosion finale...
DAWN_PART = 0.25              # ... + cette part des dégâts encaissés...
DAWN_CAP = (450.0, 45.0)      # ... jusqu'à ce plafond
DAWN_KNOCK, DAWN_LIFE = 80.0, 0.25          # elle repousse la mêlée et lui rend cette part de ses PV max
DAWN_HEAL = 0.03              # part des PV rendue chaque seconde (talent)
RESCUE_R = 240.0              # px : sauve un régiment chancelant de plus loin que les autres héros
THORNS = 0.20
# Talents qui changent les règles
T_THORNS, T_RICOCHET, T_CIRCLE = "represailles", "rebond", "provocation"
T_DOUBLE, T_LIVING, T_MARTYR = "double_serment", "bouclier_vivant", "martyr"
T_BURN, T_PACE, T_DAWN = "mur_ardent", "procession", "aube"
# Réflexes de l'IA
AI_BACK = 70.0                # px derrière le milieu de ses lignes (120 pour les autres)
AI_SHOVE = 6                  # monstres dans le cône
AI_FOES, AI_FOES_R = 8, 110.0 # un régiment est « au contact » à partir de tant de monstres si près
AI_WALL = 40.0                # px entre le premier rang et le mur
AI_VOW_HP = 0.4               # il ne se lie pas sous cette part de ses PV


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


class PaladinMechanic(HeroMechanic):
    rescue_r = RESCUE_R
    ai_back = AI_BACK
    guards = True

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.fervor = 0.0
        self.calm = 0.0                            # s depuis le dernier coup encaissé
        self.keep = False                          # le joueur garde sa Ferveur
        self.target: int | None = None             # régiment désigné (Serment)
        self.vows: list[dict] = []                 # {reg, left, share, blessed, taken}
        self.walls: list[dict] = []                # les siens, aussi dans World.light_walls
        self.stand = 0.0                           # s restantes du Dernier rempart
        self.stand_r = self.stand_taken = self.stand_power = 0.0
        self.heal_acc = 0.0

    def has(self, talent: str) -> bool:
        return self.hero.ranks.get(talent, 0) > 0

    @property
    def thorns(self) -> float:
        return THORNS if self.has(T_THORNS) else 0.0

    @property
    def blessing(self) -> bool:
        """Le prochain sort (hors ultime) sera-t-il béni ?"""
        return self.fervor >= BLESS_COST and not self.keep


    def _fx(self, world, owner: int, kind: str, to, r: float, src, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(to[0]), "y": round(to[1]),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": 0, **extra})

    def on_input(self, world, owner: int, data: dict[str, int]) -> bool:
        if data.get("op") != 1:
            return False
        self.keep = not data.get("on", 1)
        return True

    # ---- lancement
    def refuses(self, sp: SpellDef) -> bool:
        return self.stand > 0 and sp.id == "paladin_stand"

    def pick(self, world, owner: int, sp: SpellDef, x: float, y: float, reg: int | None) -> bool:
        if sp.id != "paladin_oath":
            return True
        self.target = reg
        return reg is not None and world.ally_in_reach(reg, *world.hero_position(owner), sp.range + ALLY_SLACK)

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        if play.mode == "stand":
            self.stand, self.stand_r, self.stand_taken, self.stand_power = STAND_TIME, sp.radius, 0.0, play.power
            self.heal_acc = 0.0
            world.hold_hero(owner, lock=True)
            self._fx(world, owner, "paladin_banner", pos, sp.radius, pos, dur=STAND_TIME)
            return
        blessed = self.blessing
        if blessed:
            self.fervor -= BLESS_COST
        if play.mode == "shove":
            self._shove(world, owner, sp, at(SHOVE_HIT, level) * play.power, pos, x, y, blessed)
        elif play.mode == "oath":
            self._swear(world, owner, pos, play.power, blessed)
        elif play.mode == "wall":
            self._raise(world, owner, pos, x, y, play.power, blessed)

    def _shove(self, world, owner: int, sp: SpellDef, dmg: float, pos, x: float, y: float, blessed: bool) -> None:
        d = math.hypot(x - pos[0], y - pos[1])
        ux, uy = ((x - pos[0]) / d, (y - pos[1]) / d) if d > 1.0 else (1.0, 0.0)
        half = SHOVE_HALF * (2.0 if blessed else 1.0)
        hit = world.monsters_in_cone(*pos, ux, uy, sp.radius, half)
        bounced = []
        if self.has(T_RICOCHET) and len(hit):
            ex, ey = pos[0] + ux * sp.radius, pos[1] + uy * sp.radius
            near = np.setdiff1d(world.monsters_near(ex, ey, RICOCHET_R), hit)
            near = near[np.argsort(np.hypot(world.x[near] - ex, world.y[near] - ey), kind="stable")][:RICOCHET_HITS]
            bounced = [[round(float(world.x[u])), round(float(world.y[u]))] for u in near]
            hit = np.r_[hit, near]
        world.hit_units(owner, hit, dmg)
        world.knock_units(*pos, hit, SHOVE_KNOCK)
        lured = world.monsters_near(*pos, sp.radius) if self.has(T_CIRCLE) else hit
        world.taunt_units(owner, np.union1d(lured, hit), SHOVE_TAUNT)
        if blessed:
            world.freeze_units(hit, SHOVE_STUN, 1.0)      # (un boss ne sent rien)
        self._fx(world, owner, "paladin_shove", (pos[0] + ux * sp.radius, pos[1] + uy * sp.radius), sp.radius, pos,
                 half=round(half, 3), blessed=int(blessed), n=len(hit), hops=bounced, all=int(self.has(T_CIRCLE)))

    def _swear(self, world, owner: int, pos, power: float, blessed: bool) -> None:
        regs = [self.target]
        if self.has(T_DOUBLE):                            # le second : le régiment allié le plus proche du premier
            tx, ty = world.reg_cx[self.target], world.reg_cy[self.target]
            order = np.argsort(np.hypot(world.reg_cx - tx, world.reg_cy - ty), kind="stable")
            regs += [int(r) for r in order if r != self.target and world.ally_in_reach(int(r), *pos, VOW_BREAK_R)][:1]
        share = VOW_SHARE if len(regs) == 1 else VOW_SHARE_2
        for v in list(self.vows):
            self._release(world, owner, v, "again")
        self.vows = [{"reg": r, "left": VOW_TIME * power, "share": share, "blessed": blessed, "taken": 0.0}
                     for r in regs]
        self._fx(world, owner, "paladin_link", pos, 0, pos, regs=regs, dur=round(VOW_TIME * power, 1),
                 share=round(share * 100), blessed=int(blessed))

    def _raise(self, world, owner: int, pos, x: float, y: float, power: float, blessed: bool) -> None:
        size = WALL_LEN_BLESSED if blessed else WALL_LEN
        cx, cy, tx, ty = wall_line(pos, x, y, self.to, size)
        nx, ny = -ty, tx                                  # normale, du côté opposé au Paladin
        if (cx - pos[0]) * nx + (cy - pos[1]) * ny < 0:
            nx, ny = -nx, -ny
        wall = {"x": cx, "y": cy, "tx": tx, "ty": ty, "nx": nx, "ny": ny, "half": size / 2, "left": WALL_TIME * power,
                "blessed": blessed, "level": self.hero.level}
        self.walls.append(wall)
        world.light_walls.append(wall)
        self._fx(world, owner, "paladin_light", (cx, cy), 0, pos, ang=round(math.atan2(ty, tx), 3), len=round(size),
                 dur=round(WALL_TIME * power, 1), blessed=int(blessed), burn=int(self.has(T_BURN)),
                 n=[round(nx, 3), round(ny, 3)], pace=WALL_PACE if self.has(T_PACE) else 0)

    # ---- dégâts pris pour les autres
    def on_loss(self, world, owner: int, u: int, loss: np.ndarray) -> None:
        h = self.hero
        top = h.hp_max
        men = np.flatnonzero(world.alive & (world.team == 0) & (world.reg >= 0))
        for w in self.walls:
            if w["blessed"]:
                dx, dy = world.x[men] - w["x"], world.y[men] - w["y"]
                n = dx * w["nx"] + dy * w["ny"]
                safe = men[(n <= 0) & (n >= -WALL_SHELTER_R) & (np.abs(dx * w["tx"] + dy * w["ty"]) <= w["half"])]
                loss[safe] *= WALL_SHELTER
        own = float(loss[u])
        for_others = 0.0
        armor = float(world.u_taken[u])
        for v in list(self.vows):
            crew = men[world.reg[men] == v["reg"]]
            want = np.minimum(loss[crew], np.maximum(world.hp[crew], 0.0)) * v["share"]
            total = float(want.sum()) * armor
            if total <= 0:
                continue
            room = math.inf if self.stand > 0 else float(world.hp[u]) - own - for_others - VOW_MIN_HP * top
            k = min(1.0, max(0.0, room) / total)
            loss[crew] -= want * k
            v["taken"] += total * k
            for_others += total * k
            if k < 1.0:
                self._release(world, owner, v, "hurt")
        if self.stand > 0:
            crew = men[self._sheltered(world)[world.reg[men]]]
            for_others += float(loss[crew].sum()) * STAND_CUT * STAND_PART * armor
            loss[crew] *= 1.0 - STAND_CUT
        if world.u_safe[u]:
            for_others = 0.0
        total = own + for_others
        if total <= 0:
            return
        self.calm = 0.0
        self.fervor = min(FERVOR_MAX, self.fervor + (own * FERVOR_OWN + for_others * FERVOR_VOW) / top)
        self.stand_taken += total
        loss[u] = min(total, max(0.0, float(world.hp[u]) - 1.0)) if self.stand > 0 else total

    def _sheltered(self, world) -> np.ndarray:
        """Par régiment : protégé par le Dernier rempart ?"""
        x, y = world.hero_position(self.hero.owner)
        return world.troop_regs() & (np.hypot(world.reg_cx - x, world.reg_cy - y) <= self.stand_r)

    def on_factors(self, world, owner: int) -> None:
        """Moral : bloqué autour de l'étendard ; un régiment lié ne chancelle pas (talent)."""
        if self.stand > 0 and world.hero_unit(owner) >= 0:
            on = self._sheltered(world)
            world.f_morale[on] = 0.0
            world.reg_steady[on] = np.maximum(world.reg_steady[on], 0.2)
        if self.vows and self.has(T_LIVING):
            r = [v["reg"] for v in self.vows]
            world.reg_steady[r] = np.maximum(world.reg_steady[r], 0.2)

    # ---- à chaque pas
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        for w in list(self.walls):                        # un mur dressé reste, même si le Paladin tombe
            w["left"] -= dt
            if w["left"] <= 1e-9:
                self.walls.remove(w)
                world.light_walls.remove(w)
                continue
            if self.has(T_PACE):
                w["x"] = min(max(w["x"] + w["nx"] * WALL_PACE * dt, 0.0), world.w - 1.0)
                w["y"] = min(max(w["y"] + w["ny"] * WALL_PACE * dt, 0.0), world.h - 1.0)
            if self.has(T_BURN):
                hot = world.monsters_along(w["x"] - w["tx"] * w["half"], w["y"] - w["ty"] * w["half"],
                                           w["x"] + w["tx"] * w["half"], w["y"] + w["ty"] * w["half"], WALL_BURN_R)
                world.ignite_units(owner, hot, at(WALL_BURN, w["level"]), 0.5)
        if not alive:
            return
        self.calm += dt
        if self.calm > FERVOR_CALM:
            self.fervor = max(0.0, self.fervor - FERVOR_FALL * dt)
        pos = world.hero_position(owner)
        line = world.troop_regs() if self.vows else None
        for v in list(self.vows):
            v["left"] -= dt
            if v["left"] <= 1e-9:
                self._release(world, owner, v, "end")
            elif not line[v["reg"]]:
                self._release(world, owner, v, "lost")
            elif not world.ally_in_reach(v["reg"], *pos, VOW_BREAK_R):
                self._release(world, owner, v, "far")
        if self.stand > 0:
            self._stand(world, owner, dt, pos)

    def _stand(self, world, owner: int, dt: float, pos) -> None:
        self.stand -= dt
        if self.has(T_DAWN):
            self.heal_acc += dt
            if self.heal_acc >= 1.0 - 1e-9:
                self.heal_acc -= 1.0
                world.troops_zone(owner, *pos, self.stand_r, DAWN_HEAL)
        if self.stand > 1e-9:
            return
        self.stand = 0.0
        world.hold_hero(owner, lock=False)
        lvl = self.hero.level
        dmg = min(at(DAWN_CAP, lvl), at(DAWN_HIT, lvl) + DAWN_PART * self.stand_taken) * self.stand_power
        foes = world.monsters_near(*pos, self.stand_r)
        world.hit_units(owner, foes, dmg)
        world.knock_units(*pos, foes, DAWN_KNOCK)
        world.heal_hero(owner, DAWN_LIFE * self.hero.hp_max)   # sinon il finit à 1 PV au milieu de la horde
        self.fervor, self.calm = FERVOR_MAX, 0.0
        self._fx(world, owner, "paladin_dawn", pos, self.stand_r, pos,
                 power=round(min(1.0, dmg / (at(DAWN_CAP, lvl) * self.stand_power)), 2))

    def _release(self, world, owner: int, v: dict, how: str) -> None:
        """Un lien prend fin (`how` : end, far, hurt, lost, again, death) ; béni, il rend une partie en soins."""
        self.vows.remove(v)
        healed = 0.0
        if v["blessed"] and v["taken"] > 0:
            healed = world.mend_reg(owner, v["reg"], v["taken"] * VOW_GIVE_BACK)
        x, y = float(world.reg_cx[v["reg"]]), float(world.reg_cy[v["reg"]])
        self._fx(world, owner, "paladin_unlink", (x, y), 0, (x, y), reg=v["reg"], how=how, heal=round(healed),
                 taken=round(v["taken"]))

    def on_death(self, world, owner: int) -> None:
        for v in list(self.vows):
            if self.has(T_MARTYR):
                men = np.flatnonzero(world.alive & (world.team == 0) & (world.reg == v["reg"]))
                world.mend_units(owner, men, MARTYR_HEAL)
            self._release(world, owner, v, "death")
        self.fervor = self.stand = 0.0
        world.hold_hero(owner, lock=False)

    def state_for_client(self) -> dict:
        return {"kind": "paladin", "fervor": int(self.fervor + 1e-6), "cost": round(BLESS_COST), "keep": int(self.keep),
                "blessed": int(self.blessing), "half": round(SHOVE_HALF, 3), "wall": [WALL_LEN, WALL_LEN_BLESSED],
                "drag": WALL_DRAG, "vows": [[v["reg"], round(v["left"], 1)] for v in self.vows],
                "double": int(self.has(T_DOUBLE)), "stand": round(self.stand, 1), "break_r": round(VOW_BREAK_R),
                "rescue_r": round(RESCUE_R)}

    # ---- commandants IA
    def ai_cast(self, world, owner: int, u: int) -> None:
        """Réflexes simples : un ou deux sorts utiles à la fois, jamais dans le vide."""
        h = self.hero
        x, y = float(world.x[u]), float(world.y[u])
        foes = world.monsters_near(x, y, 420.0)
        if not len(foes) or self.stand > 0:
            return
        fx, fy = world.x[foes], world.y[foes]
        regs = np.flatnonzero(world.troop_regs() & (np.hypot(world.reg_cx - x, world.reg_cy - y) <= 300.0))
        busy = [int(r) for r in regs
                if (np.hypot(fx - world.reg_cx[r], fy - world.reg_cy[r]) <= AI_FOES_R).sum() >= AI_FOES]
        life = float(world.hp[u]) / h.hp_max
        shaky = [r for r in busy if world.reg_morale[r] < 45 or world.reg_waver[r] > 0]
        if h.can_cast(3) and (len(shaky) >= 2 or (busy and life < 0.3)):
            world.cast(owner, 3)
            return
        if h.can_cast(2) and shaky:                       # la ligne cède : un mur entre elle et la horde
            r = min(shaky, key=lambda q: float(world.reg_morale[q]))
            near = np.hypot(fx - world.reg_cx[r], fy - world.reg_cy[r]) <= 2 * AI_FOES_R
            dx, dy = float(fx[near].mean() - world.reg_cx[r]), float(fy[near].mean() - world.reg_cy[r])
            d = math.hypot(dx, dy) or 1.0
            tx, ty, half = -dy / d, dx / d, (WALL_LEN_BLESSED if self.blessing else WALL_LEN) / 2
            wx, wy = float(world.reg_cx[r]) + dx / d * AI_WALL, float(world.reg_cy[r]) + dy / d * AI_WALL
            world.cast(owner, 2, wx - tx * half, wy - ty * half, to=(wx + tx * half, wy + ty * half))
        if h.can_cast(1) and busy and not self.vows and life > AI_VOW_HP:
            for r in sorted(busy, key=lambda q: float(world.reg_morale[q]) + 100.0 * world.reg_alive[q]
                            / world.reg_cap[q]):
                if world.cast(owner, 1, float(world.reg_cx[r]), float(world.reg_cy[r]), r):
                    break
        if h.can_cast(0):
            reach = h.spells[0].radius
            d = np.hypot(fx - x, fy - y)
            if (d <= reach).sum() >= AI_SHOVE:
                k = d <= reach
                tx, ty = float(fx[k].mean()), float(fy[k].mean())
                n = math.hypot(tx - x, ty - y) or 1.0
                if len(world.monsters_in_cone(x, y, (tx - x) / n, (ty - y) / n, reach, SHOVE_HALF)) >= AI_SHOVE:
                    world.cast(owner, 0, tx, ty)


def wall_line(pos, x: float, y: float, to, size: float) -> tuple[float, float, float, float]:
    """Mur tracé : (centre x, y, direction x, y). `to` = fin du tracé : le mur part de (x, y) vers elle ; sans tracé, il
    est centré sur (x, y), de face pour le Paladin. Jumeau client : paladinfx.js wallLine."""
    if to is not None:
        dx, dy = to[0] - x, to[1] - y
        d = math.hypot(dx, dy)
        if d > WALL_DRAG:
            return x + dx / d * size / 2, y + dy / d * size / 2, dx / d, dy / d
    dx, dy = x - pos[0], y - pos[1]
    d = math.hypot(dx, dy)
    return (x, y, -dy / d, dx / d) if d > 1.0 else (x, y, 0.0, 1.0)


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "point", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


PALADIN_SPELLS = (
    _spell("paladin_bash", "Coup de bouclier",
           "Cône court : blesse, repousse, et les monstres touchés s'en prennent à LUI pendant 4 s (sauf les boss). "
           "Béni : cône deux fois plus large, étourdis 1,5 s.", "shove", mana=25, cooldown=7, radius=130, range=130),
    _spell("paladin_oath", "Serment",
           "Sur un régiment allié, pendant 8 s : 40 % de ses dégâts vont au Paladin, réduits par son armure. Casse à "
           "plus de 260 px. Béni : la moitié de ce qu'il a pris est rendue en soins au régiment.", "oath", mana=40,
           cooldown=14, radius=40, range=240),
    _spell("paladin_wall", "Mur de lumière",
           "Glissez pour tracer une barrière de 180 px, 6 s : les monstres au sol ne passent pas, les soldats et leurs "
           "tirs si. Béni : 260 px, et 20 % de dégâts en moins juste derrière.", "wall", mana=50, cooldown=20,
           radius=90, range=300),
    _spell("paladin_stand", "Dernier rempart",
           "Plante son étendard, 8 s immobile et immortel : régiments proches sans perte de moral et 40 % de dégâts en "
           "moins. Puis une explosion repousse la horde, plus forte s'il a beaucoup encaissé ; il récupère 25 % de "
           "ses PV et toute sa Ferveur.", "stand",
           mana=100, cooldown=100, radius=260, level=6, target="none"),
)

B, S, L = "Bouclier", "Serment", "Lumière"
PALADIN_TALENTS = (
    # Bouclier : il attire et rend les coups
    TalentNode("cuir", "Plates épaisses", "+6 d'armure.", B, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("poigne", "Poigne", "Coup de bouclier : +15 % de dégâts.", B, 2,
               (SpellBonus("paladin_bash", damage=0.15),), ranks=3),
    TalentNode(T_THORNS, "Représailles", "20 % des coups reçus au contact sont renvoyés. +4 d'armure.", B, 5,
               (StatBonus(Stat.ARMOR, flat=4),), requires=("cuir",)),
    TalentNode("elan_bouclier", "Bras long", "Coup de bouclier : +15 px de portée, 0,5 s de recharge en moins.", B, 9,
               (SpellBonus("paladin_bash", radius=15, range=15, cooldown=-0.5),), ranks=2, requires=("poigne",)),
    TalentNode(T_RICOCHET, "Rebond", "Coup de bouclier : le bouclier part et touche 4 monstres de plus.", B, 13,
               (SpellBonus("paladin_bash", damage=0.10),), requires=("elan_bouclier",)),
    TalentNode(T_CIRCLE, "Provocation", "Coup de bouclier : attire tous les monstres autour de lui, pas seulement "
               "ceux du cône. +300 PV.", B, 17, (StatBonus(Stat.HP, flat=300),), requires=(T_RICOCHET, T_THORNS)),
    # Serment : il souffre pour les autres
    TalentNode("vigueur", "Vigueur", "+8 % de PV max.", S, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("endurance", "Endurance", "+3 PV régénérés par seconde.", S, 2, (StatBonus(Stat.HP_REGEN, flat=3),),
               ranks=2),
    TalentNode(T_DOUBLE, "Double serment", "Serment : lie aussi le régiment allié le plus proche du premier, 25 % "
               "chacun.", S, 5, (SpellBonus("paladin_oath", mana=-5),), requires=("vigueur",)),
    TalentNode("fidelite", "Fidélité", "Serment : +1,2 s de durée, 1 s de recharge en moins.", S, 9,
               (SpellBonus("paladin_oath", damage=0.15, cooldown=-1),), ranks=2, requires=("endurance",)),
    TalentNode(T_LIVING, "Bouclier vivant", "Un régiment lié ne peut pas chanceler.", S, 13,
               (SpellBonus("paladin_oath", range=20),), requires=("fidelite",)),
    TalentNode(T_MARTYR, "Martyr", "S'il meurt pendant un Serment, le régiment récupère 40 % de ses PV. +10 % de PV "
               "max.", S, 17, (StatBonus(Stat.HP, mult=0.10),), requires=(T_LIVING, T_DOUBLE)),
    # Lumière : le mur et l'étendard
    TalentNode("reserve", "Réserve", "+40 de mana max.", L, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("source", "Prière du soir", "+1 mana régénéré par seconde.", L, 2,
               (StatBonus(Stat.MANA_REGEN, flat=1),), ranks=2),
    TalentNode(T_BURN, "Mur ardent", "Mur de lumière : brûle les monstres qui le poussent.", L, 5,
               (SpellBonus("paladin_wall", mana=-5),), requires=("reserve",)),
    TalentNode("vigile", "Vigile", "Mur de lumière : +0,9 s de durée, 2 s de recharge en moins.", L, 9,
               (SpellBonus("paladin_wall", damage=0.15, cooldown=-2),), ranks=2, requires=("source",)),
    TalentNode(T_PACE, "Procession", "Mur de lumière : avance lentement en poussant la horde.", L, 13,
               (SpellBonus("paladin_wall", cooldown=-1),), requires=("vigile",)),
    TalentNode(T_DAWN, "Aube", "Dernier rempart : soigne aussi les régiments de 3 % de leurs PV par seconde. 20 s de "
               "recharge en moins.", L, 17, (SpellBonus("paladin_stand", cooldown=-20),), requires=(T_PACE, T_BURN)),
)

# Ordre d'achat des héros IA (un identifiant par rang) : tenir d'abord, puis ce qui aide la ligne sans adresse.
PALADIN_AI_ORDER = (
    "cuir", "vigueur", "cuir", "endurance", T_DOUBLE, T_THORNS, "vigueur", "endurance", "fidelite", "fidelite",
    "cuir", "vigueur", "reserve", T_LIVING, T_BURN, "source", T_MARTYR, "vigile", "vigile", T_PACE, T_DAWN,
)

PALADIN = HeroDef("socle", "Paladin", Stats({
    Stat.HP: (900.0, 60.0),            # PV max : 900 au niveau 1, 2 100 au niveau 21
    Stat.HP_REGEN: (2.0, 0.3),         # PV/s partout (le soin près du QG s'y ajoute)
    Stat.ATTACK: (30.0, 2.5),          # dps : 30 -> 80
    Stat.ARMOR: (25.0, 1.5),           # 25 -> 55 : dégâts reçus x 0,80 -> x 0,65
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (200.0, 10.0),          # 200 -> 400
    Stat.MANA_REGEN: (4.0, 0.25),
}), PALADIN_SPELLS, PALADIN_TALENTS, PALADIN_AI_ORDER,
    desc="Le gardien : il prend les coups à la place d'un régiment, dresse un mur de lumière, et ce qu'il encaisse "
         "devient sa force.", role="Protecteur", mechanic=PaladinMechanic)
