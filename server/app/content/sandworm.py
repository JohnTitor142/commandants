"""Ver des sables (24/12/2026, docs/FICHES_BOSS.md § 2) : le boss qui passe SOUS la ligne.

Trois temps, en boucle :
- SOUS TERRE : équipe `UNDER` (ni monstre ni soldat pour le reste de la simulation : rien ne le vise ni ne
  le blesse) ; il file tout droit vers le régiment de tireurs le plus peuplé qu'il peut atteindre ;
- il MONTE : arrivé dessous, il s'arrête et l'émergence est annoncée (message `aoe`, comme toute attaque de boss) ;
- DEHORS `OUT_TIME` s : un boss ordinaire (équipe 1), immobile, qui crache son acide (bossattacks.py) ; puis il
  replonge.

La roche l'arrête : il ne sort ni sur un plateau, ni sous un obstacle, un bâtiment ou le château.
`Worms` = `World.worms`.
"""
from __future__ import annotations

import math

import numpy as np

from .bossattacks import ATTACKS
from .buildings import BUILDINGS
from .units import HP, KIND_INDEX, REACH, SPEED

WORM = KIND_INDEX["sandworm"]
UNDER = 4                 # équipe (`World.team`) d'un ver sous terre
OUT_TIME = 14.0           # s dehors avant de replonger
WOUNDED = 0.3             # sous cette part de ses PV, il ne replonge plus…
HELD_R = 600.0            # … tant qu'un soldat est à moins de cette distance (px)
ACID_DELAY = 1.5          # s entre sa sortie et son premier jet
BODY = 42.0               # px : place qu'il lui faut autour du trou
RETARGET = 1.0            # s entre deux choix de cible sous terre
EMERGE, ACID = ATTACKS[WORM]


class Worms:
    def __init__(self, world):
        self.w = world
        self.state: dict[int, dict] = {}      # unité -> {phase: under | rise | out, t: s, x, y: but, next: s}

    # --- où peut-il sortir ?
    def solid(self, x: float, y: float) -> bool:
        """Roche, falaise, plateau, bâtiment, château ou bord de carte : il ne peut pas sortir là."""
        from ..sim import BASE_R, CELL
        w = self.w
        a = np.arange(8) * math.pi / 4
        px, py = np.r_[x, x + BODY * np.cos(a)], np.r_[y, y + BODY * np.sin(a)]
        if (px < 0).any() or (py < 0).any() or (px >= w.w).any() or (py >= w.h).any():
            return True
        cx, cy = (px // CELL).astype(np.int64), (py // CELL).astype(np.int64)
        if any(g[cx, cy].any() for g in (w.blocked, w.high, w.ramp)) or math.hypot(x - w.bx, y - w.by) < BASE_R + BODY:
            return True
        for b in np.flatnonzero(w.b_type >= 0).tolist():       # (une palissade n'a pas de fondations)
            d = BUILDINGS[w.b_type[b]]
            if not d.wall and math.hypot(x - w.b_x[b], y - w.b_y[b]) < d.radius + BODY:
                return True
        return False

    def goal(self) -> tuple[float, float] | None:
        """Milieu du régiment visé : les tireurs les plus nombreux d'abord, puis n'importe quel régiment. Tous à
        l'abri : le terrain libre le plus proche du plus gros. None : plus un régiment en ligne."""
        from ..sim import REG_LINE
        w = self.w
        regs = np.flatnonzero((w.reg_state == REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero)
        if not len(regs):
            return None
        shoots = w.ks[w.reg_kind[regs], REACH] >= 60
        regs = regs[np.lexsort((-w.reg_alive[regs], ~shoots))].tolist()
        spots = []
        for r in regs:
            men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
            if len(men):
                spots.append((float(w.x[men].mean()), float(w.y[men].mean())))
                if not self.solid(*spots[-1]):
                    return spots[-1]
        for d in range(60, 1000, 40):
            for k in range(16):
                x, y = spots[0][0] + d * math.cos(k * math.pi / 8), spots[0][1] + d * math.sin(k * math.pi / 8)
                if not self.solid(x, y):
                    return x, y
        return None

    # --- le cycle
    def step(self, dt: float) -> None:
        """Avant le choix des cibles du pas."""
        w = self.w
        worms = np.flatnonzero(w.alive & (w.kind == WORM) & ((w.team == 1) | (w.team == UNDER))).tolist()
        for u in [u for u in self.state if u not in worms]:
            del self.state[u]
        for u in worms:
            s = self.state.get(u)
            if s is None:
                s = self._dive(u)
            s["t"] -= dt
            if s["phase"] == "under":
                self._dig(u, s, dt)
            elif s["phase"] == "rise":
                if s["t"] <= 0:
                    self._out(u, s)
            elif s["t"] <= 0 and self._may_dive(u):
                self._dive(u)
            elif s["t"] < ACID.warn and w.hp[u] >= WOUNDED * w.ks[WORM, HP]:     # il va plonger : plus de jet qui
                w.boss_cd[u] = max(w.boss_cd.get(u, 0.0), 2 * dt)                 # tomberait sans lui

    def heading(self, u: int) -> float | None:
        """Il reste tourné vers le jet d'acide qu'il annonce."""
        return next((a["p"][0] for a in self.w.aoes if a["boss"] == u and a["shape"] == "line"), None)

    def _may_dive(self, u: int) -> bool:
        w = self.w
        from ..sim import BASE_R
        if self.goal() is None:                                # plus personne à chasser : au château, et il y reste
            return math.hypot(w.x[u] - w.bx, w.y[u] - w.by) > BASE_R + BODY
        if w.hp[u] >= WOUNDED * w.ks[WORM, HP]:
            return True
        sold = np.flatnonzero(w.alive & (w.team == 0))
        return not (np.hypot(w.x[sold] - w.x[u], w.y[sold] - w.y[u]) < HELD_R).any()

    def _dive(self, u: int) -> dict:
        from ..sim import ANIM_ROUT
        w = self.w
        w.team[u], w.anim[u] = UNDER, ANIM_ROUT                # (animation 3 = la bosse de terre)
        w.vx[u] = w.vy[u] = 0.0
        # Rien de ce qu'il a subi dehors ne le suit sous terre
        w.spell_dmg[u], w.spell_by[u], w.spell_src[u] = 0.0, -1, -1
        w.slow[u] = w.slow_m[u] = w.u_taken[u] = 1.0
        w.slow_t[u] = w.ice_t[u] = w.burn_t[u] = w.kb_t[u] = w.vuln_t[u] = w.taunt_t[u] = w.mark_t[u] = 0.0
        self.state[u] = s = {"phase": "under", "t": 0.0, "next": 0.0, "x": 0.0, "y": 0.0}
        return s

    def _dig(self, u: int, s: dict, dt: float) -> None:
        w = self.w
        s["next"] -= dt
        if s["next"] <= 0:
            s["next"] = RETARGET
            g = self.goal()
            s["hunt"] = g is not None
            s["x"], s["y"] = g or (w.bx, w.by)
        dx, dy = s["x"] - w.x[u], s["y"] - w.y[u]
        d = math.hypot(dx, dy)
        step = float(w.ks[WORM, SPEED]) * w.aug.monster_speed() * dt
        if d > 1e-6:
            w.face[u] = math.atan2(dy, dx)
            w.x[u] += dx / d * min(step, d)
            w.y[u] += dy / d * min(step, d)
        from ..sim import BASE_R
        if not s["hunt"]:                                      # plus un soldat en ligne : le château
            if d <= BASE_R:
                self._out(u, s)
        elif d <= step:
            s["phase"], s["t"] = "rise", EMERGE.warn
            w.announce_aoe(u, EMERGE, [(float(w.x[u]), float(w.y[u]), -1)])

    def _out(self, u: int, s: dict) -> None:
        from ..sim import ANIM_IDLE
        w = self.w
        w.team[u], w.anim[u] = 1, ANIM_IDLE
        w.m_seg[u] = -1
        s["phase"], s["t"] = "out", OUT_TIME
        w.boss_cd[u] = ACID_DELAY
