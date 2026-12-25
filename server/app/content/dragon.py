"""Dragon de cendre (24/12/2026, docs/FICHES_BOSS.md § 4) : le boss final, qui oblige à changer de plan.

- Il ARRIVE en volant, puis alterne deux phases dont le compte à rebours est affiché (`state`) ;
- EN VOL (`World.u_air`, comme un héros en plein vol) : la mêlée ne l'atteint pas ; tireurs, tours et sorts, si. Il
  survole les rangs et lâche une traînée de feu annoncée, puis le sol brûle. En fureur : deux traînées croisées ;
- AU SOL : un boss ordinaire (il marche, il mord) qui reçoit x GROUND_TAKEN ; souffle devant lui, coup de queue
  derrière lui : on l'attaque par les flancs.

En l'air, `Dragons` le déplace elle-même (`boss_hold` : ni la foule ni la carte de flux ne le poussent). Valeurs =
premiers jets."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from .bossattacks import ATTACKS, damage_for, inside
from .units import HP, KIND_INDEX

DRAGON = KIND_INDEX["dragon"]
TRAIL, BREATH, TAIL = ATTACKS[DRAGON]
AIR_TIME, FURY_AIR, GROUND_TIME = 20.0, 14.0, 25.0     # s
FURY = 0.5                   # sous cette part de ses PV
GROUND_TAKEN = 1.3           # dégâts reçus x, posé
CRUISE = 150.0               # px/s en vol
NEAR = 500.0                 # px : à cette distance d'un régiment, la phase de vol commence
SWAP_R = 900.0               # px : il change de cible s'il y en a une autre si près
ORBIT = 240.0                # px : il tourne autour de sa cible entre deux passages
PASS_TIME = 1.0              # s pour parcourir une traînée
CROSS = 2.0                  # s entre les deux traînées croisées
FIRE_TIME, FIRE_DMG = 8.0, 0.025    # sol en feu : s, part des PV max par seconde (vague 1)
LAND_TIME = 1.2              # s de descente
LAND_AT = 170.0              # px devant le régiment visé, côté extérieur
FIRST, AFTER_PASS, AFTER_LAND = 2.0, 2.0, 3.0    # s avant : 1re traînée, traînée suivante, 1re attaque au sol
TAIL_MIN = 4                 # soldats derrière lui pour qu'un coup de queue vaille la peine
FRONT = math.radians(60)     # il souffle d'abord sur ceux qui sont devant lui


@dataclass
class Dragon:
    unit: int
    phase: str = "come"              # come | air | land | ground
    t: float = 0.0                   # s avant la phase suivante
    cd: float = FIRST
    passes: list = field(default_factory=list)      # traînées annoncées : {x, y, ang, t}, dans l'ordre
    leg: dict | None = None          # trajet rapide en cours : {x, y, x2, y2, t, dur}
    last: int = -1                   # dernier régiment visé
    tail: bool = False               # sa dernière attaque au sol était la queue
    turn: float = 0.0
    fury: bool = False
    vuln: float = 1.0                # voir World.hold_taken
    taken: float = 1.0


class Dragons:
    def __init__(self, world) -> None:
        self.w = world
        self.list: list[Dragon] = []
        self.fires: list[dict] = []          # sol en feu : {x, y, p, left, dmg}

    def step(self, dt: float) -> None:
        """Avant le choix des cibles du pas."""
        w = self.w
        here = np.flatnonzero(w.alive & (w.kind == DRAGON) & (w.team == 1)).tolist()
        self.list = [k for k in self.list if k.unit in here]
        known = {k.unit for k in self.list}
        for u in here:
            if u not in known:
                k = Dragon(u)
                self.list.append(k)
                self._up(k)
                self._fx(k, "arrive", dir=w._dir_name(float(w.x[u]), float(w.y[u])))
        for k in self.list:
            if not k.fury and w.hp[k.unit] < FURY * w.ks[DRAGON, HP]:
                k.fury = True
                self._fx(k, "fury")
            if k.phase == "ground":
                self._ground(k, dt)
            else:
                self._air(k, dt)
            w.hold_taken(k, GROUND_TAKEN if k.phase == "ground" else 1.0)
        self._burn(dt)

    # --- en vol
    def _up(self, k: Dragon) -> None:
        w, u = self.w, k.unit
        w.u_air[u] = w.u_fly[u] = True
        w.vx[u] = w.vy[u] = 0.0
        w.boss_dash.pop(u, None)

    def goal(self, k: Dragon) -> tuple[int, float, float] | None:
        """(régiment, x, y) : le plus proche, si possible pas le même que la dernière fois."""
        from ..sim import REG_LINE
        w, u = self.w, k.unit
        regs = np.flatnonzero((w.reg_state == REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero)
        if not len(regs):
            return None
        d = np.hypot(w.reg_cx[regs] - w.x[u], w.reg_cy[regs] - w.y[u])
        others = d[regs != k.last]
        if len(others) and others.min() < SWAP_R:
            d = np.where(regs == k.last, np.inf, d)
        r = int(regs[np.argmin(d)])
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        if not len(men):
            return r, float(w.reg_cx[r]), float(w.reg_cy[r])
        return r, float(w.x[men].mean()), float(w.y[men].mean())

    def _air(self, k: Dragon, dt: float) -> None:
        w, u = self.w, k.unit
        w.boss_hold[u] = 1.0                       # (rien d'autre ne le déplace, et il ne mord pas)
        if k.leg:
            if self._glide(k, dt):
                return
            if k.phase == "land":
                self._landed(k)
                return
        g = self.goal(k)
        if k.phase == "come":
            x, y = (g[1], g[2]) if g else (w.bx, w.by)
            if math.hypot(x - w.x[u], y - w.y[u]) > NEAR:
                self._fly(k, x, y, dt)
                return
            if g is None:
                self._land(k, None)
                return
            k.phase, k.t, k.cd = "air", FURY_AIR if k.fury else AIR_TIME, FIRST
        k.t -= dt
        k.cd -= dt
        if k.passes:
            for p in k.passes:
                p["t"] -= dt
            p = k.passes[0]
            if p["t"] > dt / 2:                    # il va se placer au début de la traînée, à temps
                self._fly(k, p["x"], p["y"], dt, math.hypot(p["x"] - w.x[u], p["y"] - w.y[u]) / p["t"])
                return
            k.passes.pop(0)
            c, s = math.cos(p["ang"]), math.sin(p["ang"])
            n = TRAIL.params[0]
            w.x[u], w.y[u] = p["x"], p["y"]
            self._leg(k, p["x"] + c * n, p["y"] + s * n, PASS_TIME)
            self.fires.append({"x": p["x"], "y": p["y"], "p": (p["ang"], *TRAIL.params), "left": FIRE_TIME,
                               "dmg": damage_for(FIRE_DMG, w.wave)})
            self._fx(k, "fire", x=round(p["x"]), y=round(p["y"]), ang=round(p["ang"], 3), len=n, wide=TRAIL.params[1],
                     dur=FIRE_TIME)
            k.cd = AFTER_PASS
            return
        if k.t <= 0 or g is None:
            self._land(k, g)
            return
        need = TRAIL.warn + PASS_TIME + (CROSS if k.fury else 0.0)
        if k.cd <= 0 and k.t >= need and w.fighting():
            self._strafe(k, *g)
            return
        k.turn += CRUISE / ORBIT * dt
        self._fly(k, g[1] + ORBIT * math.cos(k.turn), g[2] + ORBIT * math.sin(k.turn), dt)

    def _strafe(self, k: Dragon, r: int, x: float, y: float) -> None:
        """Annonce une traînée le long des rangs du régiment `r` (on l'évite en avançant ou en reculant) ; en
        fureur, une seconde la croise."""
        w, u = self.w, k.unit
        k.last = r
        n = TRAIL.params[0] / 2
        for i in range(2 if k.fury else 1):
            ang = float(w.reg_face[r]) + math.pi / 2 * (1 - i)
            fx, fy = (w.x[u], w.y[u]) if not i else (k.passes[0]["x"] + 2 * n * math.cos(k.passes[0]["ang"]),
                                                     k.passes[0]["y"] + 2 * n * math.sin(k.passes[0]["ang"]))
            if (fx - x) * math.cos(ang) + (fy - y) * math.sin(ang) > 0:      # il commence par le bout le plus proche
                ang += math.pi
            sx, sy = x - n * math.cos(ang), y - n * math.sin(ang)
            warn = TRAIL.warn + i * CROSS
            w.announce_aoe(u, replace(TRAIL, warn=warn), [(x, y, -1)], (sx, sy))
            k.passes.append({"x": sx, "y": sy, "ang": ang, "t": warn})

    def _fly(self, k: Dragon, x: float, y: float, dt: float, speed: float = CRUISE) -> None:
        """Vers (x, y) ; au-delà de la vitesse de croisière, le client reçoit le trajet entier (`leg`)."""
        w, u = self.w, k.unit
        dx, dy = x - float(w.x[u]), y - float(w.y[u])
        d = math.hypot(dx, dy)
        if d < 1.0:
            return
        if speed > CRUISE:
            self._leg(k, x, y, d / speed)
            return
        go = min(d, CRUISE * dt)
        w.face[u] = math.atan2(dy, dx)
        w.x[u] = np.clip(w.x[u] + dx / d * go, 2, w.w - 2)
        w.y[u] = np.clip(w.y[u] + dy / d * go, 2, w.h - 2)

    def _leg(self, k: Dragon, x: float, y: float, dur: float) -> None:
        w, u = self.w, k.unit
        x, y = float(np.clip(x, 2, w.w - 2)), float(np.clip(y, 2, w.h - 2))
        k.leg = {"x": float(w.x[u]), "y": float(w.y[u]), "x2": x, "y2": y, "t": 0.0, "dur": max(dur, 0.05)}
        w.face[u] = math.atan2(y - w.y[u], x - w.x[u])
        self._fx(k, "leg", x2=round(x), y2=round(y), dur=round(dur, 2))

    def _glide(self, k: Dragon, dt: float) -> bool:
        """Avance sur son trajet ; False : arrivé."""
        w, u, g = self.w, k.unit, k.leg
        g["t"] += dt
        part = min(1.0, g["t"] / g["dur"])
        w.x[u], w.y[u] = g["x"] + (g["x2"] - g["x"]) * part, g["y"] + (g["y2"] - g["y"]) * part
        if k.phase == "air":
            k.t -= dt
            for p in k.passes:
                p["t"] -= dt
        if part >= 1.0 - 1e-9:
            k.leg = None
        return k.leg is not None

    # --- au sol
    def _land(self, k: Dragon, g: tuple[int, float, float] | None) -> None:
        """Il se pose devant le régiment visé, côté extérieur, sur un terrain que tout le monde peut atteindre."""
        w, u = self.w, k.unit
        x, y = (g[1], g[2]) if g else (float(w.x[u]), float(w.y[u]))
        out = math.atan2(y - w.by, x - w.bx)
        if g:
            x, y = x + LAND_AT * math.cos(out), y + LAND_AT * math.sin(out)
        for d in range(0, 2400, 40):
            near = [(x + d * math.cos(out + a * math.pi / 8), y + d * math.sin(out + a * math.pi / 8))
                    for a in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8)[:16 if d else 1]]
            spot = next((p for p in near if not w.worms.solid(*p) and not w.over_perch(*p)), None)
            if spot:
                break
        else:
            spot = w.nearest_ground(x, y)
        k.phase = "land"
        self._leg(k, *spot, max(LAND_TIME, math.hypot(spot[0] - w.x[u], spot[1] - w.y[u]) / 500.0))

    def _landed(self, k: Dragon) -> None:
        w, u = self.w, k.unit
        w.u_air[u] = w.u_fly[u] = False
        w.boss_hold.pop(u, None)
        w.m_seg[u] = -1
        k.phase, k.t, k.cd = "ground", GROUND_TIME, AFTER_LAND
        g = self.goal(k)
        if g:
            w.face[u] = math.atan2(g[2] - w.y[u], g[1] - w.x[u])
        self._fx(k, "land")

    def _ground(self, k: Dragon, dt: float) -> None:
        w, u = self.w, k.unit
        k.t -= dt
        k.cd -= dt
        if u in w.boss_hold:                       # il souffle : il ne bouge plus et ne décolle pas
            return
        if k.t <= 0 and self.goal(k) is not None:
            self._up(k)
            k.phase, k.t, k.cd = "air", FURY_AIR if k.fury else AIR_TIME, FIRST
            self._fx(k, "up")
            return
        if k.cd <= 0 and w.fighting():
            self._strike(k)

    def _strike(self, k: Dragon) -> None:
        w, u = self.w, k.unit
        sold = np.flatnonzero(w.alive & (w.team == 0) & ~w.u_air)
        dx, dy = w.x[sold] - w.x[u], w.y[sold] - w.y[u]
        d = np.hypot(dx, dy)
        off = np.abs((np.arctan2(dy, dx) - w.face[u] + math.pi) % (2 * math.pi) - math.pi)
        behind = int(((d <= TAIL.params[0]) & (off >= math.pi - TAIL.params[1])).sum()) >= TAIL_MIN
        ok = d <= BREATH.reach
        if not (behind and (not k.tail or not ok.any())):
            if (ok & (off <= FRONT)).any():
                ok &= off <= FRONT
            if not ok.any():
                return
            i = int(np.argmin(np.where(ok, d, np.inf)))
            w.face[u] = math.atan2(dy[i], dx[i])
            atk, k.tail = BREATH, False
        else:
            atk, k.tail = TAIL, True
        ang = float(w.face[u]) + (math.pi if atk is TAIL else 0.0)
        w.announce_aoe(u, atk, [(float(w.x[u]) + math.cos(ang), float(w.y[u]) + math.sin(ang), -1)])
        w.boss_hold[u] = atk.warn + 0.4
        k.cd = atk.cooldown

    # --- sol en feu
    def _burn(self, dt: float) -> None:
        w = self.w
        if not self.fires:
            return
        sold = np.flatnonzero(w.alive & (w.team == 0) & ~w.u_air)
        hot = np.zeros(len(sold))
        for f in self.fires:                        # deux feux qui se croisent ne brûlent pas deux fois
            f["left"] -= dt
            hot = np.maximum(hot, f["dmg"] * inside("line", f["p"], f["x"], f["y"], w.x[sold], w.y[sold]))
        self.fires = [f for f in self.fires if f["left"] > 0]
        w.aoe_dmg[sold] += hot * w.ks[w.kind[sold], HP] * w.forge.share(sold) * dt
        w.aoe_hit = True

    # --- messages
    def _fx(self, k: Dragon, stage: str, **more) -> None:
        w, u = self.w, k.unit
        w.emit_fx({"t": "dragon", "stage": stage, "u": u, "x": round(float(w.x[u])), "y": round(float(w.y[u])), **more})

    def state(self) -> list[dict]:
        """Une entrée par dragon : phase, s restantes (null : pas de compte à rebours), fureur."""
        return [{"u": k.unit, "phase": "air" if k.phase == "land" else k.phase,
                 "left": None if k.phase == "come" else round(max(0.0, k.t), 1), "fury": k.fury} for k in self.list]
