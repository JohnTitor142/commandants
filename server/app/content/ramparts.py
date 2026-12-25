"""Murailles et portes (24/12/2026) : une palissade TERMINÉE s'améliore en muraille, une muraille se perce d'une porte.

- PALISSADE : les alliés se faufilent entre les pieux ; elle n'arrête que les monstres au sol.
- MURAILLE (`raise_wall`, WALL_TIME s, prix par tronçon, sans ouvrier) : un chemin de ronde où l'on MONTE par
  l'intérieur seulement. Dessus, on est EN HAUTEUR, comme sur un plateau : portée x 1,25, tirs venus d'en bas x 0,7.
  Tant que le mur tient, la mêlée du dehors n'atteint pas ceux du haut (elle frappe le mur), et leur
  mêlée n'atteint pas le dehors.
  Le côté extérieur est infranchissable : un régiment fait le tour, ou passe par une porte OUVERTE. L'extérieur est à
  l'opposé du château ; `flip` le retourne.
- PORTE (`pierce`) : GATE_PIECES tronçons de muraille voisins. Ouverte, tout le monde passe, la horde aussi (elle ne la
  frappe plus) ; fermée, c'est un mur (sans chemin de ronde). On ne ferme jamais une porte sur quelqu'un (`busy`). Une
  porte neuve est ouverte. Ses tronçons partagent leurs PV : elle tombe d'un coup.

Personne ne reste enfermé pour de bon : fuyards et volants passent, un ouvrier passe par une porte ouverte s'il y en a
une (sinon par une échelle), un régiment IA sans autre chemin aussi. Un régiment de JOUEUR attend qu'on lui ouvre.

Géométrie : un tronçon = une boîte de 32 px de long ; `b_ang` = sa direction u, son côté EXTÉRIEUR est n = (sin, -cos),
comme l'avant d'une ligne tracée de gauche à droite. Deux grilles refaites quand un bâtiment change (`refresh`) :
fine (4 px) : dessus (TOP), face infranchissable (FACE), passage (PASS) ; cases de
marche (32 px) fermées par un mur (`cells`)."""
from __future__ import annotations

import math

import numpy as np

from .buildings import BUILDINGS, GATE, PALISADE, WALL, WALLS

CELL, OCELL, PAD = 32, 4, 4        # mêmes valeurs que sim.py (qui importe ce module ; vérifié par test_ramparts)
WALL_TIME, GATE_TIME = 12.0, 8.0   # s
GATE_PIECES = 3                    # tronçons d'une porte (96 px)
HALF = 16.0                        # demi-longueur d'un tronçon
TOP_IN, TOP_OUT = -18.0, 14.0      # chemin de ronde, mesuré selon n
FACE_OUT = 24.0                    # face extérieure : de TOP_OUT à FACE_OUT
SEAL = 23.0                        # demi-épaisseur des cases fermées (aucun passage en diagonale entre deux cases)
OFF = 48.0                         # du milieu du mur à la première case de marche libre
TOP, FACE, PASS = 1, 2, 3           # grille fine : chemin de ronde, face extérieure, passage d'une porte ouverte
FRONT = 7.0                        # premier rang d'une garnison, au bord extérieur (le second tient encore dessus)
JOIN = 36.0                        # px : deux bouts de murs plus proches que cela sont soudés
MID, RIM = -6.0, 20.0              # milieu et demi-épaisseur du mur (escalier compris) : rayon des raccords
EDGE = 6                           # px laissés libres aux bouts d'une garnison (une porte voisine se ferme quand même)
NOSE = np.array([0, 8, -8, 16, -16, 24, -24, 32, -32, 40, -40])      # px le long du mur : ouvertures cherchées
SNAP, SNAP_ANG = 26.0, 0.45        # px, rad : un ordre donné à moins de cela d'un mur y poste le régiment


class Ramparts:
    def __init__(self, world):
        self.w = world
        n = len(world.b_type)
        self.open = np.zeros(n, dtype=bool)
        self.gate = np.full(n, -1, dtype=np.int64)      # tronçon -> 1er tronçon de sa porte (ou du percement en cours)
        self.any = False                                 # au moins une muraille ou une porte terminée ?
        self.grid = None                                 # grille fine, créée à la première muraille
        self.cells = np.zeros((world.cols, world.rows), dtype=bool)
        self.owner_seg = np.full((world.cols, world.rows), -1, dtype=np.int64)   # tronçon le plus proche de la case
        self.march, self.walk = world.march_cost, world.plain_cost
        self.climb = np.zeros(len(world.alive), dtype=bool)      # soldats IA qui passent par une échelle (ce pas)
        self.version = -1

    # ------------------------------------------------------------------ grilles
    def _axes(self, b):
        a = self.w.b_ang[b]
        return np.cos(a), np.sin(a), np.sin(a), -np.cos(a)      # u, puis n (extérieur)

    def refresh(self) -> None:
        w = self.w
        if self.version == w.b_version:
            return
        self.version = w.b_version
        segs = np.flatnonzero(np.isin(w.b_type, (WALL, GATE)) & (w.b_prog >= 1.0))
        key = (segs.tobytes(), w.b_type[segs].tobytes(), w.b_ang[segs].tobytes(), self.open[segs].tobytes())
        if key == getattr(self, "_key", None) or (not len(segs) and not self.any):
            return
        self._key = key
        self.any = bool(len(segs))
        if self.grid is None:
            self.grid = np.zeros((w.ocols + 2 * PAD) * (w.orows + 2 * PAD), dtype=np.uint8)
        self.grid[:] = 0
        self.cells[:] = False
        self.owner_seg[:] = -1
        self.segs = segs
        shut, opened = segs[~self.open[segs]], segs[self.open[segs]]
        full = shut[w.b_type[shut] == GATE]
        idx, along, perp = self._raster(shut, OCELL)
        self.grid[idx[(np.abs(along) <= 30.0) & (perp > TOP_OUT) & (perp <= FACE_OUT)]] = FACE
        walk = np.isin(shut, full, invert=True)[:, None, None]
        self.grid[idx[walk & (np.abs(along) <= HALF + 2) & (perp >= TOP_IN) & (perp <= TOP_OUT)]] = TOP
        self.grid[idx[~walk & (np.abs(along) <= HALF + 2) & (perp >= TOP_IN) & (perp <= FACE_OUT)]] = FACE
        i, along, perp = self._raster(shut, CELL)
        self.cells.ravel()[i[(np.abs(along) <= 20.0) & (np.abs(perp) <= SEAL)]] = True
        near = np.hypot(along, perp) <= 46.0
        far = np.argsort(-np.hypot(along, perp)[near], kind="stable")          # le plus proche écrit en dernier
        self.owner_seg.ravel()[i[near][far]] = np.broadcast_to(shut[:, None, None], i.shape)[near][far]
        self._weld()
        if len(opened):                                  # le passage est libre, montants compris
            idx, along, perp = self._raster(opened, OCELL)
            self.grid[idx[(np.abs(along) <= HALF) & (np.abs(perp) <= 40.0)]] = PASS
            i, along, perp = self._raster(opened, CELL)
            self.cells.ravel()[i[(np.abs(along) <= HALF) & (np.abs(perp) <= SEAL)]] = False
        self.march = np.where(self.cells, 0, w.march_cost).astype(np.int8)
        self.walk = np.where(self.cells, 0, w.plain_cost).astype(np.int8)
        w.reg_guide.clear()
        for r in np.flatnonzero(w.reg_moving & (w.reg_state == 0)).tolist():     # chemins coupés, ou enfin ouverts
            if w.reg_shut[r] or w.reg_climb[r] or not self._still_clear(r):
                w._plan_path(r)

    def _raster(self, segs, size):
        """Cases de côté `size` autour de chaque tronçon : (indice à plat, écart le long du mur, écart selon n)."""
        w = self.w
        m = int(42 // size) + 2
        off = np.arange(-m, m + 1)
        cols, rows = (w.ocols, w.orows) if size == OCELL else (w.cols, w.rows)
        x, y = w.b_x[segs][:, None, None], w.b_y[segs][:, None, None]
        ci = np.clip((x // size).astype(np.int64) + off[None, :, None], 0, cols - 1)
        cj = np.clip((y // size).astype(np.int64) + off[None, None, :], 0, rows - 1)
        ci, cj = np.broadcast_arrays(ci, cj)
        ux, uy, nx, ny = (v[:, None, None] for v in self._axes(segs))
        dx, dy = (ci + 0.5) * size - x, (cj + 0.5) * size - y
        flat = (ci + PAD) * (rows + 2 * PAD) + cj + PAD if size == OCELL else ci * rows + cj
        return flat, dx * ux + dy * uy, dx * nx + dy * ny

    def at(self, x, y) -> np.ndarray:
        """Contenu de la grille fine sous ces points (0, TOP, FACE ou PASS)."""
        w = self.w
        i = np.clip(np.asarray(x) // OCELL, 0, w.ocols - 1).astype(np.int64) + PAD
        j = np.clip(np.asarray(y) // OCELL, 0, w.orows - 1).astype(np.int64) + PAD
        return self.grid[i * (w.orows + 2 * PAD) + j]

    def part(self, x0, y0, x1, y1) -> np.ndarray:
        """Part (0 à 1) de chaque segment parcourue avant de buter sur une face (1 = libre)."""
        out = np.ones(len(x0))
        if not self.any or not len(out):
            return out
        dx, dy = x1 - x0, y1 - y0
        n = min(400, int(np.hypot(dx, dy).max() // 6) + 2)
        for k in range(n, 0, -1):
            t = k / n
            out[self.at(x0 + dx * t, y0 + dy * t) == FACE] = (k - 1) / n
        return out

    def crossed(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        return self.any and bool(self.part(*(np.array([v]) for v in (x0, y0, x1, y1)))[0] < 1.0)

    def side(self, x, y) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Mur le plus proche de chaque point : (tronçon ou -1, écart le long, écart selon n)."""
        w = self.w
        s = self.owner_seg[np.clip(np.asarray(x) // CELL, 0, w.cols - 1).astype(np.int64),
                           np.clip(np.asarray(y) // CELL, 0, w.rows - 1).astype(np.int64)]
        ux, uy, nx, ny = self._axes(np.maximum(s, 0))
        dx, dy = x - w.b_x[np.maximum(s, 0)], y - w.b_y[np.maximum(s, 0)]
        return s, dx * ux + dy * uy, dx * nx + dy * ny

    def near(self, x: np.ndarray, y: np.ndarray, r: float) -> np.ndarray:
        """Ces points sont-ils à moins de `r` px d'une muraille ?"""
        if not self.any:
            return np.zeros(len(x), dtype=bool)
        w = self.w
        return (np.hypot(x[:, None] - w.b_x[self.segs][None], y[:, None] - w.b_y[self.segs][None]) < r).any(axis=1)

    # ------------------------------------------------------------------ se déplacer
    def skirt(self, x, y, dist) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Soldats collés dehors contre un mur qu'ils doivent passer : le LONGER du côté où le chemin est le plus court
        (`dist(x, y)` = distance à pied jusqu'à leur régiment), jusqu'à une porte ouverte ou au bout, puis entrer tout
        droit. Renvoie (indices, direction x, direction y)."""
        w = self.w
        shuts = self.segs[~self.open[self.segs]]
        if not len(shuts):
            return np.zeros(0, dtype=np.int64), np.zeros(0), np.zeros(0)
        ux, uy, nx, ny = self._axes(shuts)
        ox, oy = x[:, None] - w.b_x[shuts], y[:, None] - w.b_y[shuts]
        s = np.argmin(np.hypot(ox, oy), axis=1)                  # (la grille de `side` est trop grossière)
        i = np.arange(len(x))
        s, along, perp = shuts[s], np.abs(ox * ux + oy * uy)[i, s], (ox * nx + oy * ny)[i, s]
        k = np.flatnonzero((along < 48.0) & (perp > TOP_OUT) & (perp < FACE_OUT + 20))
        if not len(k):
            return k, np.zeros(0), np.zeros(0)
        ux, uy, nx, ny = self._axes(s[k])

        def at(t, p):                                            # points à `t` px le long du mur, à `p` px de son axe
            return x[k] + ux * t + nx * (p - perp[k]), y[k] + uy * t + ny * (p - perp[k])
        # Où passe-t-on, et du bon côté ? Une ouverture toute proche : droit dessus ; sinon, là où le chemin est court
        clear = (self.at(*at((NOSE[:, None] + (-6, 0, 6))[:, :, None], (TOP_OUT + FACE_OUT) / 2)) != FACE).all(axis=1)
        gap = clear & (dist(*at(NOSE[:, None], -40)) < dist(*at(NOSE[:, None], 60)))
        side = dist(*at(np.array([[48], [-48]]), 48))
        way = np.where(gap.any(axis=0), np.sign(NOSE[gap.argmax(axis=0)]), np.where(side[0] < side[1], 1.0, -1.0))
        inward = gap[0]
        push = np.where(perp[k] < FACE_OUT + 5, 0.6, 0.0)        # au large du parement, sinon il frotte
        gx, gy = np.where(inward, -nx, ux * way + nx * push), np.where(inward, -ny, uy * way + ny * push)
        n = np.maximum(np.hypot(gx, gy), 1e-6)
        return k, gx / n, gy / n

    def off(self, x: float, y: float) -> tuple[float, float]:
        """Le point lui-même s'il est sur une case libre, sinon la case libre du même côté du mur."""
        w = self.w
        for _ in range(3):
            if not self.cells[min(max(int(x // CELL), 0), w.cols - 1), min(max(int(y // CELL), 0), w.rows - 1)]:
                break
            s, _, perp = (v.item() for v in self.side(np.array(x), np.array(y)))
            if s < 0:
                break
            _, _, nx, ny = self._axes(s)
            push = (OFF if perp > TOP_OUT + 4 else -OFF) - perp
            x, y = float(x + nx * push), float(y + ny * push)
        return x, y

    def _still_clear(self, r: int) -> bool:
        w = self.w
        pts = [(float(w.reg_cx[r]), float(w.reg_cy[r])), *w.reg_path[r], (float(w.reg_tx[r]), float(w.reg_ty[r]))]
        return not any(self.crossed(*a, *b) for a, b in zip(pts[:-1], pts[1:], strict=True))

    def sheltered(self, m: np.ndarray, s: np.ndarray) -> np.ndarray:
        """Couples (monstre au sol, soldat) hors d'atteinte l'un de l'autre : la face d'un mur les sépare, ou le soldat
        est en haut et le monstre en bas, ailleurs qu'au pied de l'escalier (devant, ou au bout du mur)."""
        w = self.w
        out = np.zeros(len(m), dtype=bool)
        if not self.any or not len(m):
            return out
        seg, _, _ = self.side(w.x[s], w.y[s])
        top = self.at(w.x[s], w.y[s]) == TOP
        k = np.flatnonzero((seg >= 0) | top | (self.side(w.x[m], w.y[m])[0] >= 0))
        if not len(k):
            return out
        m, s, b, top = m[k], s[k], np.maximum(seg[k], 0), top[k] & (seg[k] >= 0)
        _, _, nx, ny = self._axes(b)
        front = (w.x[m] - w.b_x[b]) * nx + (w.y[m] - w.b_y[b]) * ny > TOP_IN
        below = self.at(w.x[m], w.y[m]) != TOP
        out[k] = (top & below & front) | (self.part(w.x[m], w.y[m], w.x[s], w.y[s]) < 1.0)
        return out

    # ------------------------------------------------------------------ raccords
    def joints(self) -> list[tuple]:
        """Bouts de murs voisins (moins de JOIN px, angle quelconque) : un raccord ARRONDI les soude, en jeu comme à
        l'écran (jumeau : rampart.js wallJoints). Un raccord = (tronçon a, tronçon b, P, Q, na, nb) : capsule autour
        de PQ, n = côtés extérieurs. Des tronçons qui se suivent bout à bout n'en ont pas besoin."""
        w, segs = self.w, self.segs
        n = len(segs)
        if n < 2:
            return []
        ux, uy, nx, ny = self._axes(segs)
        x, y = w.b_x[segs], w.b_y[segs]
        ex, ey = np.r_[x - ux * HALF, x + ux * HALF], np.r_[y - uy * HALF, y + uy * HALF]
        who = np.tile(np.arange(n), 2)
        out, seen = [], set()
        for i in range(2 * n):
            d = np.hypot(ex - ex[i], ey - ey[i])
            other = np.hypot(ex - ex[(i + n) % (2 * n)], ey - ey[(i + n) % (2 * n)])
            near, back = np.minimum(d[:n], d[n:]), np.minimum(other[:n], other[n:])
            d[np.tile(back < near, 2) | (who == who[i])] = np.inf      # (celui-là tient déjà à l'autre bout)
            j = int(np.argmin(d))
            a, b = int(who[i]), int(who[j])
            key = (min(i, j), max(i, j))
            if d[j] > JOIN or key in seen or (d[j] < 3.0 and ux[a] * ux[b] + uy[a] * uy[b] > 0.995):
                continue
            seen.add(key)
            i2, j2 = key
            a, b = int(who[i2]), int(who[j2])
            out.append((int(segs[a]), int(segs[b]), (ex[i2] + nx[a] * MID, ey[i2] + ny[a] * MID),
                        (ex[j2] + nx[b] * MID, ey[j2] + ny[b] * MID), (nx[a], ny[a]), (nx[b], ny[b])))
        return out

    def _weld(self) -> None:
        """Les raccords dans les grilles : dessus praticable, face extérieure, cases de marche fermées."""
        w = self.w
        for a, b, p, q, na, nb in self.joints():
            for size in (OCELL, CELL):
                pad, cols, rows = (PAD, w.ocols, w.orows) if size == OCELL else (0, w.cols, w.rows)
                r = RIM + 12.0
                box = [np.arange(max(0, int((min(u, v) - r) // size)), min(top, int((max(u, v) + r) // size) + 1))
                       for u, v, top in zip(p, q, (cols, rows), strict=True)]
                ci, cj = (v.ravel() for v in np.meshgrid(*box, indexing="ij"))
                x, y = (ci + 0.5) * size, (cj + 0.5) * size
                vx, vy = q[0] - p[0], q[1] - p[1]
                t = np.clip(((x - p[0]) * vx + (y - p[1]) * vy) / (vx * vx + vy * vy + 1e-9), 0.0, 1.0)
                dx, dy = x - p[0] - vx * t, y - p[1] - vy * t
                far = np.hypot(dx, dy)
                if size == CELL:
                    self.cells[ci[far <= SEAL], cj[far <= SEAL]] = True
                    continue
                free = np.ones(len(x), dtype=bool)               # (les tronçons eux-mêmes restent tels quels)
                for s in (a, b):
                    ux, uy, nx, ny = self._axes(s)
                    free &= (np.abs((x - w.b_x[s]) * ux + (y - w.b_y[s]) * uy) > HALF) | (
                        np.abs((x - w.b_x[s]) * nx + (y - w.b_y[s]) * ny + 6.0) > RIM)
                at = (ci + pad) * (rows + 2 * pad) + cj + pad
                top = free & (far <= RIM)
                front = (dx * na[0] + dy * na[1] > 0) | (dx * nb[0] + dy * nb[1] > 0)
                face = free & ~top & front & (far <= RIM + 10.0) & (self.grid[at] == 0)
                self.grid[at[top]] = TOP
                self.grid[at[face]] = FACE

    # ------------------------------------------------------------------ poster une garnison
    def _straight(self, b: int) -> tuple[float, float]:
        """Étendue du chemin de ronde rectiligne qui passe par `b` : écarts le long de u, bouts compris."""
        w = self.w
        ux, uy, nx, ny = self._axes(b)
        walls = self.segs[w.b_type[self.segs] == WALL]
        dx, dy = w.b_x[walls] - w.b_x[b], w.b_y[walls] - w.b_y[b]
        same = (np.cos(w.b_ang[walls] - w.b_ang[b]) > 0.98) & (np.abs(dx * nx + dy * ny) < 6.0)
        at = np.sort((dx * ux + dy * uy)[same])
        i = int(np.argmin(np.abs(at)))
        lo = hi = i
        while lo > 0 and at[lo] - at[lo - 1] < 40.0:
            lo -= 1
        while hi + 1 < len(at) and at[hi + 1] - at[hi] < 40.0:
            hi += 1
        return float(at[lo]) - HALF, float(at[hi]) + HALF

    def garrison(self, x: float, y: float, face: float | None, files: int, men: int, gap: float,
                 spread: bool = False):
        """Ordre donné sur une muraille : le régiment s'aligne dessus, face au dehors, premier rang au bord. `spread`
        (un clic, un seul régiment) l'étale sur deux rangs ; un tracé (`face`) garde sa largeur, s'il suit le mur.
        Renvoie (x, y, orientation, rangées), ou None. Jumeau du client : controls.js garrison."""
        if not self.any:
            return None
        w = self.w
        walls = self.segs[w.b_type[self.segs] == WALL]
        if not len(walls):
            return None
        ux, uy, nx, ny = self._axes(walls)
        dx, dy = x - w.b_x[walls], y - w.b_y[walls]
        along, perp = dx * ux + dy * uy, dx * nx + dy * ny
        ok = (np.abs(along) <= HALF + 4) & (np.abs(perp) <= SNAP)
        if not ok.any():
            return None
        i = int(np.argmin(np.where(ok, np.abs(perp) + np.abs(along) / 4, np.inf)))
        b = int(walls[i])
        out = math.atan2(ny[i], nx[i])
        if face is not None and abs(math.sin(face - out)) > math.sin(SNAP_ANG):
            return None
        lo, hi = self._straight(b)
        lo, hi = lo + EDGE, hi - EDGE
        room = max(1, int((hi - lo) // gap))
        files = min(room, max(1, math.ceil(men / 2)) if spread else files)
        half = (files - 1) * gap / 2 + gap / 2
        t = float(np.clip(along[i], lo + half, hi - half)) if hi - lo >= 2 * half else (lo + hi) / 2
        return (float(w.b_x[b] + ux[i] * t + nx[i] * FRONT), float(w.b_y[b] + uy[i] * t + ny[i] * FRONT), out, files)

    # ------------------------------------------------------------------ améliorer, percer, ouvrir
    def mine(self, owner: int, b: int, *types: int) -> bool:
        w = self.w
        return 0 <= b < len(w.b_type) and w.b_type[b] in types and w.b_owner[b] == owner and w.b_prog[b] >= 1.0

    def run(self, b: int) -> list[int]:
        """Tronçons terminés du même type et du même commandant qui touchent `b` de proche en proche, lui d'abord."""
        w = self.w
        left = np.flatnonzero((w.b_type == w.b_type[b]) & (w.b_owner == w.b_owner[b]) & (w.b_prog >= 1.0))
        left = left[left != b]
        run, k = [b], 0
        while k < len(run) and len(left):
            near = np.hypot(w.b_x[left] - w.b_x[run[k]], w.b_y[left] - w.b_y[run[k]]) <= 3 * HALF
            run += left[near].tolist()
            left = left[~near]
            k += 1
        return run

    def _refuse(self, owner: int, why: str) -> bool:
        self.w.notify(owner, why)
        return False

    def raise_wall(self, owner: int, b: int, whole: bool = True) -> int:
        """Palissade -> muraille : tout l'ouvrage (`whole`) ou ce seul tronçon, tant qu'il y a de l'or, du tronçon
        choisi vers les bouts. Renvoie le nombre de tronçons lancés."""
        if not self.mine(owner, b, PALISADE):
            return 0
        w = self.w
        todo = [s for s in (self.run(b) if whole else [b]) if w.b_up[s] < 0]
        price = w.building_cost(WALL)
        n = min(len(todo), int((w.gold[owner] + 1e-6) // price) if price > 0 else len(todo))
        for s in todo[:n]:
            w.b_up[s] = 0.0
        w.gold[owner] -= n * price
        if todo and n < len(todo):
            self._refuse(owner, f"Pas assez d'or : {n} tronçon(s) sur {len(todo)} en travaux.")
        return n

    def trio(self, b: int) -> list[int]:
        """Les tronçons de muraille alignés qui deviendraient une porte autour de `b` ([] : pas la place)."""
        w = self.w
        ux, uy, nx, ny = self._axes(b)
        s = np.flatnonzero((w.b_type == WALL) & (w.b_owner == w.b_owner[b]) & (w.b_up < 0))
        dx, dy = w.b_x[s] - w.b_x[b], w.b_y[s] - w.b_y[b]
        t = dx * ux + dy * uy
        ok = (np.cos(w.b_ang[s] - w.b_ang[b]) > 0.95) & (np.abs(dx * nx + dy * ny) < 8.0)
        at = {}
        for k in range(1 - GATE_PIECES, GATE_PIECES):
            hit = np.flatnonzero(ok & (np.abs(t - 2 * HALF * k) < 6.0))
            if len(hit):
                at[k] = int(s[hit[0]])
        for lo in (-1, 0, -2):                           # `b` au milieu, sinon à un bout
            if all(k in at for k in range(lo, lo + GATE_PIECES)):
                return [at[k] for k in range(lo, lo + GATE_PIECES)]
        return []

    def pierce(self, owner: int, b: int) -> bool:
        w = self.w
        if not self.mine(owner, b, WALL) or w.b_up[b] >= 0:
            return False
        trio = self.trio(b)
        price = GATE_PIECES * w.building_cost(GATE)
        if not trio:
            return self._refuse(owner, f"Porte impossible : il faut {GATE_PIECES} tronçons de muraille alignés.")
        if w.gold[owner] < price:
            return self._refuse(owner, "Porte impossible : pas assez d'or.")
        w.gold[owner] -= price
        w.b_up[trio] = 0.0
        self.gate[trio] = trio[0]
        return True

    def pieces(self, b: int) -> np.ndarray:
        return np.flatnonzero(self.gate == self.gate[b]) if self.gate[b] >= 0 else np.array([b])

    def cancel(self, owner: int, b: int) -> bool:
        """Travaux annulés, remboursés en entier (tout l'ouvrage pour une palissade)."""
        w = self.w
        if not self.mine(owner, b, PALISADE, WALL) or w.b_up[b] < 0:
            return False
        todo = np.array(self.run(b)) if w.b_type[b] == PALISADE else self.pieces(b)
        self._stop(todo[w.b_up[todo] >= 0])
        return True

    def _stop(self, segs: np.ndarray) -> None:
        w = self.w
        for s in segs.tolist():
            w.gold[w.b_owner[s]] += w.building_cost(WALL if w.b_type[s] == PALISADE else GATE)
            w.b_up[s], self.gate[s] = -1.0, -1

    def time(self, b: int) -> float:
        return WALL_TIME if self.w.b_type[b] == PALISADE else GATE_TIME

    def update(self, dt: float) -> None:
        """Travaux en cours."""
        w = self.w
        up = np.flatnonzero((w.b_up >= 0) & np.isin(w.b_type, (PALISADE, WALL)))
        if not len(up):
            return
        w.b_up[up] += dt
        need = np.where(w.b_type[up] == PALISADE, WALL_TIME, GATE_TIME)
        for b in up[w.b_up[up] >= need - 1e-9].tolist():
            old, new = int(w.b_type[b]), WALL if w.b_type[b] == PALISADE else GATE
            w.b_hp[b] *= BUILDINGS[new].hp / BUILDINGS[old].hp
            w.b_type[b], w.b_up[b] = new, -1.0
            if new == WALL:
                _, _, nx, ny = self._axes(b)
                if (w.b_x[b] - w.bx) * nx + (w.b_y[b] - w.by) * ny < 0:     # l'extérieur tourne le dos au château
                    w.b_ang[b] += math.pi
            else:
                self.open[b] = True
            w.b_version += 1

    def busy(self, b: int) -> bool:
        """Quelqu'un (soldat, ouvrier, monstre) est-il dans le passage de cette porte ?"""
        w = self.w
        u = np.flatnonzero(w.alive & ~w.u_air & ~w.u_fly)
        for p in self.pieces(b).tolist():
            ux, uy, nx, ny = self._axes(p)
            dx, dy = w.x[u] - w.b_x[p], w.y[u] - w.b_y[p]
            if ((np.abs(dx * ux + dy * uy) <= HALF + 1) & (np.abs(dx * nx + dy * ny) <= FACE_OUT + 4)).any():
                return True
        return False

    def toggle(self, owner: int, b: int, opened: bool) -> bool:
        """Ouvrir ou fermer une porte ; jamais fermée sur quelqu'un."""
        if not self.mine(owner, b, GATE) or self.open[b] == opened:
            return False
        if not opened and self.busy(b):
            return self._refuse(owner, "Impossible de fermer la porte : quelqu'un est dans le passage.")
        self.open[self.pieces(b)] = opened
        self.w.b_version += 1
        return True

    def flip(self, owner: int, b: int) -> bool:
        """Changer de côté l'accès au chemin de ronde de tout le mur ; pas tant qu'il y a du monde dessus."""
        w = self.w
        if not self.mine(owner, b, WALL):
            return False
        self.refresh()
        run = np.array(self.run(b))
        u = np.flatnonzero(w.alive & (w.team == 0))
        seg, along, perp = self.side(w.x[u], w.y[u])
        if (np.isin(seg, run) & (np.abs(along) <= HALF + 4) & (np.abs(perp) <= FACE_OUT + 4)).any():
            return self._refuse(owner, "Impossible de retourner le mur : des soldats sont dessus ou contre lui.")
        w.b_ang[run] += math.pi
        w.b_version += 1
        return True

    def raze(self, owner: int, b: int) -> bool:
        """Démolir son propre tronçon (une porte : en entier). Rien n'est rendu, sauf des travaux en cours."""
        if not self.mine(owner, b, PALISADE, WALL, GATE):
            return False
        for p in self.pieces(b).tolist():
            self.w._free_building(p)
        return True

    def order(self, owner: int, b: int, do: str, one: bool = False) -> bool:
        """Ordre d'un joueur (message `wall`)."""
        if do == "raise":
            return self.raise_wall(owner, b, not one) > 0
        if do in ("open", "close"):
            return self.toggle(owner, b, do == "open")
        return {"gate": self.pierce, "cancel": self.cancel, "flip": self.flip, "raze": self.raze}[do](owner, b)

    # ------------------------------------------------------------------ crochets de sim.py
    def share(self) -> None:
        """Les tronçons d'une porte ont les mêmes PV."""
        w = self.w
        for g in np.unique(self.gate[(w.b_type == GATE) & (self.gate >= 0)]).tolist():
            p = np.flatnonzero(self.gate == g)
            w.b_hp[p] = w.b_hp[p].mean()

    def gone(self, b: int) -> None:
        """Bâtiment détruit ou démoli : ses travaux sont remboursés, un percement perd ses autres tronçons."""
        w = self.w
        if w.b_type[b] in (PALISADE, WALL) and w.b_up[b] >= 0:
            self._stop(self.pieces(b))
        self.gate[b], self.open[b] = -1, False

    def state(self, b: int) -> list[int]:
        """Fin de la ligne d'un tronçon de porte dans le message `buildings` : [1 fermée / 2 ouverte / 3 ouverte et
        occupée (0 : en percement), 1er tronçon]."""
        if self.gate[b] < 0:
            return []
        if self.w.b_type[b] != GATE:
            return [0, int(self.gate[b])]
        return [1 if not self.open[b] else 3 if self.busy(b) else 2, int(self.gate[b])]


assert WALL in WALLS and GATE in WALLS
