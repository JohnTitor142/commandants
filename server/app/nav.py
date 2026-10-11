"""Navigation sur grille (aucun I/O, aucune règle de jeu).

Notion de jeu : une « carte des distances » (flow field) donne, pour chaque case de la grille, la distance à
pied jusqu'à une destination en contournant les obstacles. Pour avancer, une unité regarde la case voisine la
plus proche de la destination et s'y dirige : c'est une « descente de pente ». UNE carte suffit pour TOUT un
groupe qui va au même endroit, quelle que soit la position de chacun (c'est ce qui rend 240 unités abordables).

Les calculs lourds (Dijkstra) sont faits en C par tcod ; la pente (case suivante) est précalculée par numpy.
"""
from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Callable

import numpy as np
import tcod.path

from .maps import MapDef

UNREACHABLE = int(np.iinfo(np.int32).max)
# Les 8 voisins d'une case (pas droit puis diagonales).
NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def _poly_mask(gx: np.ndarray, gy: np.ndarray, poly: tuple, margin: float) -> np.ndarray:
    """Cases dont le centre est dans le polygone CONVEXE agrandi de `margin` (agrandissement « en onglet » :
    un peu plus large aux coins, donc prudent)."""
    pts = np.asarray(poly, dtype=float)
    area = np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
    worst = np.full(gx.shape, -np.inf)
    for i in range(len(pts)):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
        ex, ey = bx - ax, by - ay
        n = math.hypot(ex, ey) or 1.0
        nx, ny = (ey / n, -ex / n) if area > 0 else (-ey / n, ex / n)   # normale sortante
        worst = np.maximum(worst, (gx - ax) * nx + (gy - ay) * ny)
    return worst < margin


class NavGrid:
    """Grille de navigation générée à partir de la carte. Les bâtiments s'y ajoutent / retirent en cours de
    partie (`block_rect`) ; `version` change alors, ce qui invalide les cartes des distances en cache."""

    CARDINAL, DIAGONAL = 2, 3          # coûts d'un pas droit / en diagonale (≈ 1 : 1,41)

    def __init__(self, m: MapDef, cell: float, margin: float) -> None:
        self.cell, self.margin = cell, margin
        self.cols, self.rows = int(m.w // cell), int(m.h // cell)
        cx = (np.arange(self.cols) + 0.5) * cell
        cy = (np.arange(self.rows) + 0.5) * cell
        self.gx, self.gy = np.meshgrid(cx, cy, indexing="ij")          # tableaux [colonne, ligne]
        st = (self.gx < margin) | (self.gy < margin) | (self.gx > m.w - margin) | (self.gy > m.h - margin)
        for b in m.blockers:
            st |= _poly_mask(self.gx, self.gy, b.poly, margin)
        for ob in m.obstacles:
            st |= np.hypot(self.gx - ob.x, self.gy - ob.y) < ob.r + margin
        self.static = st
        self.dyn = np.zeros(st.shape, dtype=np.int16)                  # nb de bâtiments qui couvrent la case
        self.version = 0
        self._refresh()

    def _refresh(self) -> None:
        self._free_cache: dict[tuple[int, int], tuple[int, int]] = {}
        self.blocked = self.static | (self.dyn > 0)
        self.cost = np.where(self.blocked, 0, 1).astype(np.int8)       # 0 = infranchissable pour tcod
        self.version += 1

    def reset_dynamic(self) -> None:
        self.dyn[:] = 0
        self._refresh()

    def rect_cells(self, x0: float, y0: float, x1: float, y1: float, grow: float) -> tuple[slice, slice]:
        """Tranches de cases dont le centre est dans le rectangle agrandi de `grow`."""
        c = self.cell
        i0 = max(0, math.ceil((x0 - grow) / c - 0.5))
        i1 = min(self.cols, math.floor((x1 + grow) / c - 0.5) + 1)
        j0 = max(0, math.ceil((y0 - grow) / c - 0.5))
        j1 = min(self.rows, math.floor((y1 + grow) / c - 0.5) + 1)
        return slice(i0, max(i0, i1)), slice(j0, max(j0, j1))

    def block_rect(self, x0: float, y0: float, x1: float, y1: float, add: bool) -> None:
        si, sj = self.rect_cells(x0, y0, x1, y1, self.margin)
        self.dyn[si, sj] += 1 if add else -1
        self._refresh()

    # ------------------------------------------------------------- cases
    def cell_of(self, x: float, y: float) -> tuple[int, int]:
        i = int(x // self.cell)
        j = int(y // self.cell)
        return (min(max(i, 0), self.cols - 1), min(max(j, 0), self.rows - 1))

    def center(self, c: tuple[int, int]) -> tuple[float, float]:
        return ((c[0] + 0.5) * self.cell, (c[1] + 0.5) * self.cell)

    def is_blocked(self, c: tuple[int, int]) -> bool:
        return bool(self.blocked[c])

    def nearest_free(self, c: tuple[int, int], radius: int = 4) -> tuple[int, int]:
        """Case libre la plus proche (une unité serrée contre un bâtiment est dans une case « bloquée »)."""
        if not self.blocked[c]:
            return c
        hit = self._free_cache.get(c)
        if hit is not None:
            return hit
        res = self._search_free(c, radius)
        if len(self._free_cache) < 20000:
            self._free_cache[c] = res              # vidé à chaque changement de la grille (bâtiment)
        return res

    def _search_free(self, c: tuple[int, int], radius: int) -> tuple[int, int]:
        for r in (radius, radius * 3, max(self.cols, self.rows)):
            i0, i1 = max(0, c[0] - r), min(self.cols, c[0] + r + 1)
            j0, j1 = max(0, c[1] - r), min(self.rows, c[1] + r + 1)
            free = np.argwhere(~self.blocked[i0:i1, j0:j1])
            if len(free):
                d = (free[:, 0] + i0 - c[0]) ** 2 + (free[:, 1] + j0 - c[1]) ** 2
                i, j = free[int(np.argmin(d))]
                return (int(i + i0), int(j + j0))
        return c

    def line_clear(self, a: tuple[float, float], b: tuple[float, float]) -> bool:
        """Ligne droite praticable de a à b ? (échantillonnage tous les 1/2 case sur la grille : comme les cases
        bloquées incluent déjà la marge d'une unité, une ligne de cases libres laisse passer tout le corps)."""
        ax, ay = a
        dx, dy = b[0] - ax, b[1] - ay
        n = max(1, int(math.hypot(dx, dy) / (self.cell * 0.5)))
        blocked, c, cols, rows = self.blocked, self.cell, self.cols - 1, self.rows - 1
        for k in range(1, n + 1):
            t = k / n
            i = int((ax + dx * t) // c)
            j = int((ay + dy * t) // c)
            if i < 0 or j < 0 or i > cols or j > rows or blocked[i, j]:
                return False
        return True

    # ------------------------------------------------------- cartes des distances
    def distance_field(self, cells: list[tuple[int, int]]) -> np.ndarray:
        """Distance (par les cases libres) de chaque case à la source la plus proche ; UNREACHABLE sinon."""
        dist = tcod.path.maxarray((self.cols, self.rows), dtype=np.int32)
        for c in cells:
            dist[c] = 0
        tcod.path.dijkstra2d(dist, self.cost, self.CARDINAL, self.DIAGONAL, out=dist)
        return dist

    def next_cells(self, dist: np.ndarray) -> np.ndarray:
        """Pour chaque case (indice à plat i * rows + j) : indice de la voisine qui descend la pente, -1 si aucune
        (destination atteinte ou case isolée). Précalculé une fois par carte des distances (numpy, ~1 ms)."""
        cols, rows = self.cols, self.rows
        pad = np.full((cols + 2, rows + 2), UNREACHABLE, dtype=np.int32)
        pad[1:-1, 1:-1] = dist
        best = dist.copy()
        nxt = np.full((cols, rows), -1, dtype=np.int32)
        flat = np.arange(cols * rows, dtype=np.int32).reshape(cols, rows)
        for di, dj in NEIGHBORS:                   # 8 passes vectorielles : la voisine la plus basse gagne
            v = pad[1 + di:cols + 1 + di, 1 + dj:rows + 1 + dj]
            better = v < best
            best = np.where(better, v, best)
            nxt = np.where(better, flat + (di * rows + dj), nxt)
        return nxt.ravel()

    def ring_free(self, rect: tuple[float, float, float, float]) -> bool:
        """Toutes les cases qui entourent le rectangle (une fois agrandi de la marge) sont-elles libres ? Alors le
        bloquer ne coupe aucun chemin : tout chemin qui le traversait peut le contourner par cet anneau."""
        x0, y0, x1, y1 = rect
        si, sj = self.rect_cells(x0, y0, x1, y1, self.margin)
        oi, oj = self.rect_cells(x0, y0, x1, y1, self.margin + self.cell)
        if oi.stop - oi.start != si.stop - si.start + 2 or oj.stop - oj.start != sj.stop - sj.start + 2:
            return False                           # anneau rogné par le bord de la carte
        ring = self.blocked[oi, oj].copy()
        ring[1:-1, 1:-1] = False
        return not ring.any()

    def stays_connected(self, rect: tuple[float, float, float, float], source: tuple[float, float, float, float],
                        targets: list[tuple[float, float, float, float]]) -> bool:
        """Si l'on bloquait en plus le rectangle `rect` (un bâtiment à poser), chaque rectangle de `targets` (des
        bâtiments) serait-il encore atteignable à pied depuis le rectangle `source` (un QG) ? « Atteignable » : au
        moins une case libre qui le longe. Ne modifie pas la grille. Un Dijkstra complet (~1 ms) puis des tests
        vectoriels : à n'appeler que si ring_free() a répondu non."""
        si, sj = self.rect_cells(*rect, self.margin)
        cost = self.cost.copy()
        cost[si, sj] = 0
        dist = tcod.path.maxarray((self.cols, self.rows), dtype=np.int32)
        bi, bj = self.rect_cells(*source, self.margin + self.cell * 1.5)    # cases qui longent la source
        free = cost[bi, bj] > 0
        if not free.any():
            return False
        dist[bi, bj] = np.where(free, 0, dist[bi, bj])
        tcod.path.dijkstra2d(dist, cost, self.CARDINAL, self.DIAGONAL, out=dist)
        for t in targets:
            ti, tj = self.rect_cells(*t, self.margin + self.cell * 1.5)
            if not (dist[ti, tj] < UNREACHABLE).any():
                return False
        return True

    def border_cells(self, x0: float, y0: float, x1: float, y1: float) -> list[tuple[int, int]]:
        """Cases libres qui longent un rectangle (pour viser un bâtiment, dont l'intérieur est bloqué)."""
        si, sj = self.rect_cells(x0, y0, x1, y1, self.margin + self.cell * 1.5)
        sub = ~self.blocked[si, sj]
        inner_i, inner_j = self.rect_cells(x0, y0, x1, y1, self.margin)
        sub[inner_i.start - si.start:inner_i.stop - si.start, inner_j.start - sj.start:inner_j.stop - sj.start] = False
        return [(int(i + si.start), int(j + sj.start)) for i, j in np.argwhere(sub)]


class Field:
    """Une carte des distances prête à suivre."""
    __slots__ = ("dist", "nxt", "version", "rows")

    def __init__(self, dist: np.ndarray, nxt: np.ndarray, version: int, rows: int) -> None:
        self.dist, self.nxt, self.version, self.rows = dist, nxt, version, rows

    def reachable(self, c: tuple[int, int]) -> bool:
        return bool(self.dist[c] < UNREACHABLE)

    def walk(self, c: tuple[int, int], n: int) -> tuple[int, int] | None:
        """Case atteinte après n pas de descente (ou la dernière avant l'arrivée) ; None si on est déjà arrivé."""
        k = c[0] * self.rows + c[1]
        nxt = self.nxt
        moved = False
        for _ in range(n):
            nk = nxt[k]
            if nk < 0:
                break
            k, moved = int(nk), True
        return (k // self.rows, k % self.rows) if moved else None


class FieldCache:
    """Cartes des distances partagées, rangées par clé (destination). Pour éviter les pics de tick, on n'en
    calcule que `budget` par tick : au-delà, l'unité garde l'ancienne carte (même périmée) ou va tout droit."""

    def __init__(self, nav: NavGrid, size: int, budget: int) -> None:
        self.nav, self.size, self.budget = nav, size, budget
        self.fields: OrderedDict[tuple, Field] = OrderedDict()
        self.left = budget
        self.computed = 0                      # statistiques (mesures)

    def new_tick(self) -> None:
        self.left = self.budget

    def clear(self) -> None:
        self.fields.clear()

    def get(self, key: tuple, sources: Callable[[], list[tuple[int, int]]]) -> Field | None:
        f = self.fields.get(key)
        if f is not None:
            self.fields.move_to_end(key)
            if f.version == self.nav.version or self.left <= 0:
                return f                       # à jour, ou périmée mais plus de budget ce tick-ci
        elif self.left <= 0:
            return None
        self.left -= 1
        self.computed += 1
        nav = self.nav
        dist = nav.distance_field(sources())
        f = Field(dist, nav.next_cells(dist), nav.version, nav.rows)
        self.fields[key] = f
        self.fields.move_to_end(key)
        while len(self.fields) > self.size:
            self.fields.popitem(last=False)
        return f
