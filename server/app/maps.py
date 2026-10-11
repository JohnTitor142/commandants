"""Cartes : uniquement des données (sols, obstacles infranchissables, bases). Aucune règle de jeu ici.

Une carte se décrit dans un fichier JSON (app/map_data/<nom>.json) :

- areas     : polygones (ou rectangles) qui donnent la couleur du SOL (« ground ») : décor seulement.
- blockers  : zones infranchissables CONVEXES (forêt, rochers, eau) : la physique et la navigation en dérivent.
- obstacles : cercles infranchissables (arbre isolé, rocher).
- bases     : position du QG de chaque équipe.
- symmetry  : "mirror_x" -> on ne décrit que la moitié gauche ; la moitié droite (et la base rouge) est générée
              par symétrie autour de x = largeur / 2. Garantit une carte équitable.

Voir app/map_data/README.md pour le format complet.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).with_name("map_data")

Point = tuple[float, float]


@dataclass(frozen=True)
class Area:
    id: str
    poly: tuple[Point, ...]
    ground: str = "grass"


@dataclass(frozen=True)
class Blocker:
    """Zone infranchissable convexe (forêt, rochers, eau)."""
    kind: str
    poly: tuple[Point, ...]

    def contains(self, x: float, y: float) -> bool:
        return point_in_poly(x, y, self.poly)


@dataclass(frozen=True)
class Obstacle:
    """Obstacle rond infranchissable (arbre isolé, rocher)."""
    kind: str
    x: float
    y: float
    r: float


@dataclass(frozen=True)
class MapDef:
    name: str
    w: float
    h: float
    areas: list[Area]
    blockers: list[Blocker]
    obstacles: list[Obstacle]
    hq: dict[int, Point]                  # équipe -> centre du QG
    base: str = "grass"
    description: str = ""
    lanes: dict[str, list[Point]] = field(default_factory=dict)   # repères de couloirs (pour l'IA), équipe 0


# ----------------------------------------------------------------- géométrie
def point_in_poly(x: float, y: float, pts: tuple[Point, ...]) -> bool:
    """Règle pair-impair."""
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def is_convex(pts: tuple[Point, ...]) -> bool:
    """Polygone convexe (dans un sens ou dans l'autre), sans points confondus."""
    n = len(pts)
    if n < 3:
        return False
    sign = 0
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if abs(cross) < 1e-9:
            continue
        s = 1 if cross > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return sign != 0


def seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    k = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + k * dx), py - (ay + k * dy))


def _rect_poly(x0: float, y0: float, x1: float, y1: float) -> tuple[Point, ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _poly_of(spec: dict) -> tuple[Point, ...]:
    if "rect" in spec:
        return _rect_poly(*map(float, spec["rect"]))
    return tuple((float(x), float(y)) for x, y in spec["poly"])


def _mirror(pts: tuple[Point, ...], w: float) -> tuple[Point, ...]:
    # On inverse aussi l'ordre pour garder le même sens de parcours (sans importance pour la physique).
    return tuple((w - x, y) for x, y in reversed(pts))


# ------------------------------------------------------------ cartes en JSON
def load_json(path: Path) -> MapDef:
    d = json.loads(path.read_text(encoding="utf-8"))
    w, h = map(float, d["size"])
    mirror = d.get("symmetry") == "mirror_x"
    areas = [Area(a["id"], _poly_of(a), a.get("ground", "grass")) for a in d.get("areas", [])]
    blockers = [Blocker(b.get("kind", "forest"), _poly_of(b)) for b in d.get("blockers", [])]
    obstacles = [Obstacle(o.get("kind", "rock"), float(o["at"][0]), float(o["at"][1]), float(o.get("r", 30)))
                 for o in d.get("obstacles", [])]
    for b in blockers:
        if not is_convex(b.poly):
            raise ValueError(f"{path.name} : zone infranchissable non convexe {b.poly[:3]}… (découpez-la)")
    hq = {int(b["team"]): (float(b["hq"][0]), float(b["hq"][1])) for b in d["bases"]}
    lanes = {k: [(float(x), float(y)) for x, y in v] for k, v in d.get("lanes", {}).items()}
    if mirror:
        areas += [Area(a.id + "_sym", _mirror(a.poly, w), a.ground) for a in areas]
        blockers += [Blocker(b.kind, _mirror(b.poly, w)) for b in blockers]
        obstacles += [Obstacle(o.kind, w - o.x, o.y, o.r) for o in obstacles]
        if 1 not in hq:
            hq[1] = (w - hq[0][0], hq[0][1])
    if set(hq) != {0, 1}:
        raise ValueError(f"{path.name} : il faut un QG par équipe (0 = bleu, 1 = rouge)")
    return MapDef(d["name"], w, h, areas, blockers, obstacles, hq, d.get("base", "grass"),
                  d.get("description", ""), lanes)


def available() -> list[str]:
    return sorted(p.stem for p in DATA_DIR.glob("*.json"))


def get_map(name: str) -> MapDef:
    path = DATA_DIR / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"carte inconnue : {name!r} (disponibles : {', '.join(available())})")
    return load_json(path)
