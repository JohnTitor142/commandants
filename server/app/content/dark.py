"""Spectres et chevaliers noirs (25/12/2026, docs/FICHES_BESTIAIRE.md étape 3).

- SPECTRE (vagues de nuit) : il TRAVERSE les rangs et les palissades sans s'arrêter, pas les murailles ni les murs de
  lumière. Il va d'un côté à l'autre d'un régiment, et son contact lui ôte du moral (`UnitDef.morale_hit`). Flèches,
  balles et lames lui font THIN fois leurs dégâts ; magie, explosions (tirs de zone), héros et sorts, tous les leurs.
- CHEVALIERS NOIRS : par blocs de BLOCK, en FILES colonnes, au même pas. Tant qu'ils sont HOLD ou plus, les coups
  directs venus de la face DU BLOC font GUARD fois leurs dégâts ; le bloc pivote lentement (TURN), et pas du tout s'il
  est déjà au combat devant lui. Flancs, dos, magie de zone et sorts passent. Réduit à HOLD - 1, il est rompu.

État par unité, remis à zéro quand le numéro ressert (`reset`). Valeurs = premiers jets."""
from __future__ import annotations

import math

import numpy as np

from .units import HERO_KIND, KIND_INDEX, SPEED, ZONE

SPECTRE, KNIGHT = KIND_INDEX["spectre"], KIND_INDEX["darkknight"]
MAGIC = tuple(KIND_INDEX[k] for k in ("mage", "arcanist", "warshaman", "necromancer", "windshaman", "cleric",
                                      "treewarden"))
DULL = ~ZONE.copy()                                    # par type d'attaquant : coup qu'un spectre ne sent presque pas
DULL[list(MAGIC) + [HERO_KIND]] = False

THIN = 1 / 3
HAUNT = 700.0                                          # px : il choisit un régiment dans ce rayon
BEYOND, PASS_TIME = 70.0, 8.0                          # px dépassés de l'autre côté ; s au plus par traversée

BLOCK, FILES, HOLD = 12, 6, 6
SIDE, DEPTH = 21.0, 18.0                               # px entre deux colonnes, entre deux rangs
GUARD, FACE = 0.5, math.cos(math.radians(60))
TURN = 0.45                                            # rad/s
STEADY = 0.25                                          # part de la poussée de la foule qu'ils subissent
LEAD = 20.0                                            # px : ils visent devant leur place
GATHER, STRAY = 260.0, 170.0                           # px : ils se rangent ensemble ; trop loin, il est perdu
FRESH, LOOSE = -2, -1                                  # pas encore rangé ; hors d'un bloc


class Dark:
    def __init__(self, world) -> None:
        n = len(world.alive)
        self.w = world
        self.block = np.full(n, LOOSE, dtype=np.int64)     # numéro du bloc de ce chevalier
        self.slot = np.zeros(n, dtype=np.int64)            # sa place : 0 à FILES - 1 = premier rang, de gauche à droite
        self.gait = np.ones(n)                             # x vitesse : les retardataires pressent le pas
        self.reg = np.full(n, -1, dtype=np.int64)          # spectre : régiment traversé
        self.left = np.zeros(n)                            # … s restantes pour cette traversée
        self.gx, self.gy = np.zeros(n), np.zeros(n)        # … point visé, de l'autre côté
        self.heading: dict[int, float] = {}                # bloc -> face
        self.count: dict[int, int] = {}                    # bloc -> hommes lors du dernier rangement
        self.last = 0
        self.any = self.ghosts = False

    def reset(self, units) -> None:
        self.block[units] = FRESH
        self.gait[units] = 1.0
        self.reg[units] = -1
        self.left[units] = 0.0

    def _live(self, kind: int) -> np.ndarray:
        w = self.w
        return np.flatnonzero((w.kind == kind) & w.alive & (w.team == 1))

    def step(self) -> None:
        k = self._live(KNIGHT)
        self.ghosts = bool(len(self._live(SPECTRE)))
        self.any = self.ghosts or bool(len(k))
        if len(k):
            self._muster(k)
        elif self.heading:
            self.heading.clear()
            self.count.clear()

    # --- sortie des arrivées : un bloc ne se coupe pas
    @staticmethod
    def together(special: list[int], where: list[int]) -> list[int]:
        """Tous les chevaliers d'un même bloc sortent de la même arrivée."""
        k = [i for i, s in enumerate(special) if s == KNIGHT]
        for n, i in enumerate(k):
            where[i] = where[k[n - n % BLOCK]]
        return where

    @staticmethod
    def whole(queue: list[tuple[int, int]], take: int) -> int:
        while 0 < take < len(queue) and queue[take][0] == KNIGHT and queue[take - 1] == queue[take]:
            take += 1
        return take

    # --- coups reçus
    def cover(self, dull: np.ndarray, targets: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
        """x dégâts d'un coup direct parti de (sx, sy) sur ces cibles ; `dull` : arme ordinaire (ni magie, ni zone)."""
        w, out = self.w, np.ones(len(targets))
        kind = np.where(w.team[targets] == 1, w.kind[targets], -1)
        out[(kind == SPECTRE) & dull] = THIN
        for i in np.flatnonzero((kind == KNIGHT) & dull & (self.block[targets] >= 0)).tolist():
            a = self.heading.get(int(self.block[targets[i]]))
            if a is None:
                continue
            dx, dy = float(sx[i] - w.x[targets[i]]), float(sy[i] - w.y[targets[i]])
            if dx * math.cos(a) + dy * math.sin(a) >= FACE * math.hypot(dx, dy):
                out[i] = GUARD
        return out

    # --- marche
    def through(self, mons: np.ndarray) -> np.ndarray:
        """Ceux que rien n'arrête : ils ne s'arrêtent pas pour frapper et ne frappent pas les ouvrages."""
        return self.w.kind[mons] == SPECTRE

    def steer(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray, m_target: np.ndarray, dt: float) -> None:
        """`m_target` : cible de ces mêmes monstres (-1 = aucune)."""
        if not self.any:
            return
        kind = self.w.kind[mons]
        if self.ghosts:
            self._drift(mons, np.flatnonzero(kind == SPECTRE), dx, dy, dt)
        k = np.flatnonzero((kind == KNIGHT) & (self.block[mons] >= 0))
        self.gait[mons[k]] = 1.0
        for b in np.unique(self.block[mons[k]]).tolist():
            self._advance(b, mons, k[self.block[mons[k]] == b], dx, dy, m_target, dt)

    def pace(self, mons: np.ndarray, spd: np.ndarray) -> np.ndarray:
        if not self.any:
            return spd
        k = np.flatnonzero((self.w.kind[mons] == KNIGHT) & (self.block[mons] >= 0))
        spd[k] *= self.gait[mons[k]]
        return spd

    # --- spectre
    def _drift(self, mons: np.ndarray, k: np.ndarray, dx: np.ndarray, dy: np.ndarray, dt: float) -> None:
        w, u = self.w, mons[k]
        self.left[u] -= dt
        r = self.reg[u]
        there = np.hypot(self.gx[u] - w.x[u], self.gy[u] - w.y[u]) < 14
        gone = (r >= 0) & ~w.troop_regs()[np.maximum(r, 0)]
        free = u[(r < 0) & (self.left[u] <= 0) | (r >= 0) & (there | gone | (self.left[u] <= 0))]
        self.reg[free] = -1
        regs = np.flatnonzero(w.troop_regs())
        if len(free) and len(regs):
            regs = regs[~w.wall_regs()[regs]]
        if len(free) and len(regs):
            d = np.hypot(w.reg_cx[regs] - w.x[free][:, None], w.reg_cy[regs] - w.y[free][:, None])
            i = d.argmin(axis=1)
            near = np.flatnonzero(d[np.arange(len(free)), i] <= HAUNT)
            f, r, d = free[near], regs[i[near]], d[near, i[near]] + 1e-6
            open_ = w.clear_view(w.x[f], w.y[f], w.reg_cx[r], w.reg_cy[r])
            if w.ramparts.any:
                open_ &= w.ramparts.part(w.x[f], w.y[f], w.reg_cx[r], w.reg_cy[r]) >= 1.0
            f, r, d = f[open_], r[open_], d[open_]
            self.reg[f], self.left[f] = r, PASS_TIME + d / w.ks[SPECTRE, SPEED]
            self.gx[f] = w.reg_cx[r] + (w.reg_cx[r] - w.x[f]) / d * BEYOND
            self.gy[f] = w.reg_cy[r] + (w.reg_cy[r] - w.y[f]) / d * BEYOND
        self.left[u[self.reg[u] < 0]] = 0.5                # personne à hanter : il cherche de nouveau dans 0,5 s
        k, u = k[self.reg[u] >= 0], u[self.reg[u] >= 0]
        dx[k], dy[k] = self.gx[u] - w.x[u], self.gy[u] - w.y[u]

    # --- chevaliers noirs
    def arrive(self, knights: np.ndarray) -> None:
        """Ils entrent sur la carte déjà en bloc, par douzaines, sur le même chemin et au même écart."""
        w = self.w
        for i in range(0, len(knights) - HOLD + 1, BLOCK):
            m = knights[i:i + BLOCK]
            w.m_seg[m], w.m_lane[m] = w.m_seg[m[0]], w.m_lane[m[0]]
            hx, hy = (float(v[0]) for v in w.toward_hq(w.x[m[:1]], w.y[m[:1]]))
            n = np.arange(len(m))
            s, a = (n % FILES - (FILES - 1) / 2) * SIDE, -(n // FILES) * DEPTH
            x = np.clip(w.x[m[0]] + a * hx - s * hy, 10, w.w - 10)
            y = np.clip(w.y[m[0]] + a * hy + s * hx, 10, w.h - 10)
            wall = np.array([w.solid_at(float(p), float(q)) for p, q in zip(x, y, strict=True)])
            w.x[m], w.y[m] = np.where(wall, w.x[m[0]], x), np.where(wall, w.y[m[0]], y)
            self._found(m)

    def _found(self, m: np.ndarray) -> None:
        w = self.w
        self.block[m] = self.last
        hx, hy = w.toward_hq(w.x[m], w.y[m])
        self.heading[self.last] = math.atan2(float(hy.mean()), float(hx.mean()))
        self.count[self.last] = 0
        self.last += 1

    def _muster(self, knights: np.ndarray) -> None:
        w = self.w
        for u in knights[self.block[knights] == FRESH].tolist():
            if self.block[u] != FRESH:
                continue
            new = knights[(self.block[knights] == FRESH) & (w.champions.trait[knights] < 0)]
            d = np.hypot(w.x[new] - w.x[u], w.y[new] - w.y[u])
            new = new[np.argsort(d, kind="stable")][:BLOCK]
            new = new[np.hypot(w.x[new] - w.x[u], w.y[new] - w.y[u]) <= GATHER]
            if w.champions.trait[u] >= 0 or len(new) < HOLD:
                self.block[u] = LOOSE
                continue
            self._found(new)
        for b in list(self.heading):
            m = knights[self.block[knights] == b]
            if len(m):
                far = np.hypot(w.x[m] - np.median(w.x[m]), w.y[m] - np.median(w.y[m])) > STRAY
                self.block[m[far]] = LOOSE
                m = m[~far]
            if len(m) < HOLD:                              # rompu : chacun pour soi
                self.block[m] = LOOSE
                del self.heading[b], self.count[b]
            elif len(m) != self.count[b]:                  # un homme tombé : on serre les rangs
                self._dress(b, m)

    def _dress(self, b: int, m: np.ndarray) -> None:
        w, a = self.w, self.heading[b]
        ahead = w.x[m] * math.cos(a) + w.y[m] * math.sin(a)
        aside = w.y[m] * math.cos(a) - w.x[m] * math.sin(a)
        order = np.argsort(-ahead, kind="stable")
        for q in range(0, len(m), FILES):
            row = order[q:q + FILES]
            self.slot[m[row[np.argsort(aside[row], kind="stable")]]] = q + np.arange(len(row))
        self.count[b] = len(m)

    def _advance(self, b: int, mons: np.ndarray, k: np.ndarray, dx: np.ndarray, dy: np.ndarray, m_target: np.ndarray,
                 dt: float) -> None:
        w, u = self.w, mons[k]
        a, cx, cy = self.heading[b], float(w.x[u].mean()), float(w.y[u].mean())
        busy = np.flatnonzero(m_target[k] >= 0)
        n = np.hypot(dx[k], dy[k]) + 1e-9
        want = math.atan2(float((dy[k] / n).mean()), float((dx[k] / n).mean()))
        if len(busy):                                      # il reste face à l'ennemi qu'il a devant lui
            t = m_target[k[busy]]
            to = np.arctan2(w.y[t] - w.y[u[busy]], w.x[t] - w.x[u[busy]])
            off = (to - a + math.pi) % (2 * math.pi) - math.pi
            want = a if (np.abs(off) < math.pi / 3).any() else float(to[np.abs(off).argmin()])
        off = (want - a + math.pi) % (2 * math.pi) - math.pi
        a += min(TURN * dt, abs(off)) * math.copysign(1.0, off)
        self.heading[b] = a
        hx, hy = math.cos(a), math.sin(a)
        # places : FILES par rang, le dernier rang centré
        ahead = (w.x[u] - cx) * hx + (w.y[u] - cy) * hy
        aside = -(w.x[u] - cx) * hy + (w.y[u] - cy) * hx
        rank, col = self.slot[u] // FILES, self.slot[u] % FILES
        wide = np.minimum(FILES, self.count[b] - rank * FILES)
        slot_s, slot_a = (col - (wide - 1) / 2) * SIDE, -rank * DEPTH
        slot_a = slot_a - slot_a.mean()
        late = slot_a - ahead                              # > 0 : en retard sur sa place
        fa, fs = late + LEAD, slot_s - aside
        self.gait[u] = np.clip(0.9 + late / 40.0, 0.3, 1.5)
        dx[k], dy[k] = fa * hx - fs * hy, fa * hy + fs * hx

    def state_for_client(self) -> list[list]:
        """Blocs debout : [x, y, face, nombre]."""
        if not self.heading:
            return []
        w, out = self.w, []
        for b, a in self.heading.items():
            u = np.flatnonzero(self.block == b)
            u = u[w.alive[u] & (w.kind[u] == KNIGHT)]
            if len(u) >= HOLD:
                out.append([round(float(w.x[u].mean())), round(float(w.y[u].mean())), round(a, 2), len(u)])
        return out
