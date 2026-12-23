"""Cartes (données) : un fichier JSON par carte dans `app/maps/` (le nom du fichier = identifiant). Format et méthode
pour en créer une : `app/maps/README.md`. Ce module charge, VALIDE et fournit la géométrie dont la simulation a besoin.

Chaque carte a sa taille (`size` : [largeur, hauteur] en px, multiples de 160, de 2 400 x 1 600 à 16 000 x 16 000 ; 4
800 x 3 200 par défaut) : les grilles de sim.py sont dimensionnées d'après elle. Une carte définit le QG, les obstacles,
les gisements d'or, les points d'arrivée de la horde et les SECTEURS des commandants : chacun défend une part d'un arc
de cercle autour du QG (ligne de départ, casernes, place d'armes, réserves, héros…).
- `facing` (degrés) : direction du milieu de l'arc (0 = est, 90 = sud : l'axe y descend à l'écran) ;
- `arc` (degrés) : ouverture totale, partagée en 4 secteurs égaux (360 = tout autour du QG) ;
- `ellipse` : arc aplati (positions plus étalées en y), comme sur la carte classique ;
- `fan` : orientation des régiments, de 0 (tous face à `facing`) à 1 (chacun face à l'extérieur, dans l'axe du QG).

CHEMINS DE LA HORDE (facultatifs, `paths`) : des lignes brisées tracées à la main, de l'arrivée vers le QG, chacune
avec la largeur de son couloir. Un monstre sorti d'une arrivée prend un des chemins qui partent à moins de
PATH_SNAP px d'elle et s'y tient à un écart latéral qui lui est propre ; il ne le quitte que pour attaquer un soldat ou
un ouvrier tout proche (aggro), puis le reprend. Au bout du chemin, ou sans chemin, il suit la carte fixe vers le QG.
Une carte AVEC chemins ne recalcule plus jamais sa carte de flux en partie : le coût ne dépend plus de sa taille.

PLATEAUX (facultatifs, `plateaus`, 22/12/2026) : terrain en hauteur, un rectangle bordé de FALAISES (bande de CLIFF px,
infranchissable à pied) percées de RAMPES. Tout est en multiples de CLIFF px. Règles de combat : sim.py (HIGH_*).

GISEMENTS (`deposits` : [x, y, or/s]) : communs à tous les commandants, inépuisables ; l'or/s est ce qu'y gagnent
ORE_TEAM ouvriers, trajet compris (content/workers.py).
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

from .workers import HOME_DEPOSIT_R, HOME_RING, MINE_SLOTS

W, H = 4800, 3200                 # taille par défaut (carte sans champ "size")
SIZE_STEP = 160                   # largeur et hauteur : multiples de 160 px (les grilles de sim.py tombent juste)
MIN_W, MIN_H, MAX_SIZE = 2400, 1600, 16000
OWNERS = 4
MAPS_DIR = Path(__file__).resolve().parent.parent / "maps"
DEFAULT_MAP = "grand-carrefour"   # carte de départ du serveur (variable MAP) et première du salon (17/12/2026)
TEST_MAP = "classique"            # l'ancienne carte de base : gardée pour les tests (géométrie des constantes de
                                  # sim.py), jamais proposée au salon ni dans l'éditeur, jamais remplaçable
PATH_SNAP = 800.0                 # px : un chemin « part » d'une arrivée si son 1er point est à moins de cela
PATH_W_MIN, PATH_W_MAX, PATH_W_DEF = 40, 1600, 240     # px : largeur du couloir d'un chemin
MAX_PATHS, MAX_PATH_POINTS = 32, 64
CLIFF = 64                        # px : épaisseur des falaises, et pas de la grille des plateaux. PLUS que toute portée
                                  # de mêlée (58 px) : personne ne frappe à travers une falaise, sauf les tireurs
PLATEAU_MIN = 320                 # px : plus petit côté d'un plateau (il reste 192 px à l'intérieur)
RAMP_MIN = 192                    # px : plus petite largeur d'une rampe (le centre d'un régiment y passe)
MAX_PLATEAUS, MAX_RAMPS = 24, 8
HOME_PLACES = 20                  # places de pioche conseillées près du QG : les 5 ouvriers de départ des 4 commandants
SIDES = ("n", "e", "s", "o")


@dataclass(frozen=True)
class Plateau:
    """Terrain en hauteur : rectangle (falaises comprises) et rampes (côté, distance au coin haut-gauche, largeur)."""
    x: int
    y: int
    w: int
    h: int
    ramps: tuple[tuple[str, int, int], ...]

    @property
    def rect(self) -> tuple[int, int, int, int]:
        return self.x, self.y, self.w, self.h

    @property
    def top(self) -> tuple[int, int, int, int]:
        """Rectangle du haut (sans les falaises ni les rampes)."""
        return self.x + CLIFF, self.y + CLIFF, self.w - 2 * CLIFF, self.h - 2 * CLIFF

    def side_len(self, side: str) -> int:
        return self.w if side in "ns" else self.h

    def ramp_rects(self) -> list[tuple[int, int, int, int]]:
        out = []
        for side, at, width in self.ramps:
            if side in "ns":
                out.append((self.x + at, self.y if side == "n" else self.y + self.h - CLIFF, width, CLIFF))
            else:
                out.append((self.x if side == "o" else self.x + self.w - CLIFF, self.y + at, CLIFF, width))
        return out

    def cliffs(self) -> list[tuple[int, int, int, int]]:
        """Rectangles de falaise : les 4 côtés, moins les rampes (les coins sont toujours des falaises)."""
        out = []
        for side in SIDES:
            cur = 0
            holes = sorted((at, width) for s, at, width in self.ramps if s == side)
            for at, width in [*holes, (self.side_len(side), 0)]:
                if at > cur:
                    if side in "ns":
                        out.append((self.x + cur, self.y if side == "n" else self.y + self.h - CLIFF, at - cur, CLIFF))
                    else:
                        out.append((self.x if side == "o" else self.x + self.w - CLIFF, self.y + cur, CLIFF, at - cur))
                cur = at + width
        return out

    def info(self) -> dict:
        return {"rect": list(self.rect), "ramps": [{"side": s, "at": a, "width": w} for s, a, w in self.ramps]}


@dataclass(frozen=True)
class MapDef:
    id: str
    name: str
    desc: str
    base: tuple[float, float]
    obstacles: tuple[tuple[int, int, int, int], ...]
    deposits: tuple[tuple[float, float, float], ...]
    spawns: tuple[tuple[float, float, float, float], ...]   # (x, y, écart en x, écart en y) d'une bouffée de la horde
    facing: float                  # radians
    arc: float                     # radians
    ellipse: bool
    fan: float
    size: tuple[int, int] = (W, H)  # px : largeur, hauteur du terrain
    # Chemins de la horde : (points ((x, y), …) de l'arrivée vers le QG, largeur du couloir en px)
    paths: tuple[tuple[tuple[tuple[float, float], ...], float], ...] = ()
    plateaus: tuple[Plateau, ...] = ()

    @property
    def walls(self) -> list[tuple[int, int, int, int]]:
        """Tout ce qui arrête une unité au sol : obstacles et falaises."""
        return [*self.obstacles, *(c for p in self.plateaus for c in p.cliffs())]

    @property
    def w(self) -> int:
        return self.size[0]

    @property
    def h(self) -> int:
        return self.size[1]

    @property
    def full(self) -> bool:
        """Secteurs tout autour du QG (pas de « derrière »)."""
        return self.arc >= 2 * math.pi - 1e-6

    def angle(self, u: float) -> float:
        """Angle (rad) de la fraction `u` (0..1) de l'arc complet ; le secteur du commandant o va de o/4 à (o+1)/4."""
        return self.facing + (u - 0.5) * self.arc

    def at(self, ang: float, rad: float, squash: float = 1.0) -> tuple[float, float]:
        """Point à `rad` px du QG dans la direction `ang` ; `squash` étire en y si la carte est en ellipse."""
        k = squash if self.ellipse else 1.0
        return self.base[0] + rad * math.cos(ang), self.base[1] + rad * math.sin(ang) * k

    def out(self, ang: float, squash: float = 1.0) -> tuple[float, float]:
        """Direction unitaire vers l'extérieur à l'angle `ang` (en tenant compte de l'ellipse)."""
        ox, oy = math.cos(ang), math.sin(ang) * (squash if self.ellipse else 1.0)
        n = math.hypot(ox, oy)
        return ox / n, oy / n

    def face(self, ang: float) -> float:
        """Orientation d'un régiment posté à l'angle `ang`."""
        return self.facing + (ang - self.facing) * self.fan

    def path_starts(self, spawn: int) -> list[int]:
        """Chemins qui partent de l'arrivée `spawn` (1er point à moins de PATH_SNAP px)."""
        sx, sy = self.spawns[spawn][:2]
        return [i for i, (pts, _) in enumerate(self.paths) if math.hypot(pts[0][0] - sx, pts[0][1] - sy) < PATH_SNAP]

    def info(self) -> dict:
        return {"id": self.id, "name": self.name, "desc": self.desc, "size": list(self.size)}


def _num(v, what: str) -> float:
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not abs(v) < 1e9:
        raise ValueError(f"{what} : nombre attendu, reçu {v!r}")
    return float(v)


def parse(map_id: str, data: dict) -> MapDef:
    """Construit une carte depuis le contenu d'un fichier JSON ; ValueError (message en français) si invalide."""
    def rows(key: str, n: int) -> list[tuple[float, ...]]:
        out = []
        for i, row in enumerate(data.get(key, [])):
            if not isinstance(row, list) or len(row) != n:
                raise ValueError(f"{key}[{i}] : {n} nombres attendus")
            out.append(tuple(_num(v, f"{key}[{i}]") for v in row))
        return out

    paths = []
    raw = data.get("paths", [])
    if not isinstance(raw, list):
        raise ValueError("paths : liste attendue")
    for i, p in enumerate(raw):
        pts = p.get("points") if isinstance(p, dict) else None
        if not isinstance(pts, list) or not all(isinstance(q, list) and len(q) == 2 for q in pts):
            raise ValueError(f"paths[{i}] : {{\"points\": [[x, y], …], \"width\": …}} attendu")
        paths.append((tuple((_num(q[0], f"paths[{i}]"), _num(q[1], f"paths[{i}]")) for q in pts),
                      _num(p.get("width", PATH_W_DEF), f"paths[{i}].width")))

    plateaus = []
    raw = data.get("plateaus", [])
    if not isinstance(raw, list):
        raise ValueError("plateaus : liste attendue")
    for i, p in enumerate(raw):
        rect, ramps = (p.get("rect"), p.get("ramps", [])) if isinstance(p, dict) else (None, None)
        if not isinstance(rect, list) or len(rect) != 4 or not isinstance(ramps, list) \
                or not all(isinstance(r, dict) and r.get("side") in SIDES for r in ramps):
            raise ValueError(f"plateaus[{i}] : {{\"rect\": [x, y, largeur, hauteur], \"ramps\": [{{\"side\": "
                             "\"n|e|s|o\", \"at\": …, \"width\": …}]} attendu")
        nums = [_num(v, f"plateaus[{i}]") for v in rect]
        rr = [(r["side"], _num(r.get("at"), f"plateaus[{i}].at"),
               _num(r.get("width", RAMP_MIN), f"plateaus[{i}].width")) for r in ramps]
        if any(v % CLIFF for v in [*nums, *(v for r in rr for v in r[1:])]):
            raise ValueError(f"plateau {i} : position, taille et rampes en multiples de {CLIFF} px")
        plateaus.append(Plateau(*(int(v) for v in nums), tuple((s, int(a), int(w)) for s, a, w in rr)))

    sec = data.get("sectors", {})
    b = data.get("base")
    if not isinstance(b, list) or len(b) != 2:
        raise ValueError("base : [x, y] attendu")
    base = (_num(b[0], "base"), _num(b[1], "base"))
    sz = data.get("size", [W, H])
    if not isinstance(sz, list) or len(sz) != 2:
        raise ValueError("size : [largeur, hauteur] attendu")
    m = MapDef(size=(int(_num(sz[0], "size")), int(_num(sz[1], "size"))),
        id=map_id, name=str(data.get("name", map_id))[:40], desc=str(data.get("desc", ""))[:200], base=base,
        obstacles=tuple(tuple(int(v) for v in r) for r in rows("obstacles", 4)),
        deposits=tuple(rows("deposits", 3)), spawns=tuple(rows("spawns", 4)),
        facing=math.radians(_num(sec.get("facing", 0), "sectors.facing")),
        arc=math.radians(_num(sec.get("arc", 131.78029288008), "sectors.arc")),
        ellipse=bool(sec.get("ellipse", False)), fan=_num(sec.get("fan", 1.0), "sectors.fan"), paths=tuple(paths),
        plateaus=tuple(plateaus))
    errors = validate(m)
    if errors:
        raise ValueError(" ; ".join(errors))
    return m


def _inside(x: float, y: float, rect: tuple) -> bool:
    ox, oy, ow, oh = rect
    return ox <= x < ox + ow and oy <= y < oy + oh


def _overlap(a: tuple, b: tuple) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _validate_plateaus(m: MapDef) -> list[str]:
    e = []
    bx, by = m.base
    if len(m.plateaus) > MAX_PLATEAUS:
        return [f"{MAX_PLATEAUS} plateaux au plus"]
    for i, p in enumerate(m.plateaus):
        if p.w < PLATEAU_MIN or p.h < PLATEAU_MIN:
            e.append(f"plateau {i} : au moins {PLATEAU_MIN} x {PLATEAU_MIN} px")
            continue
        if p.x < 0 or p.y < 0 or p.x + p.w > m.w or p.y + p.h > m.h:
            e.append(f"plateau {i} : hors du terrain")
        if math.hypot(max(p.x - bx, 0, bx - p.x - p.w), max(p.y - by, 0, by - p.y - p.h)) < 400:
            e.append(f"plateau {i} : trop près du QG (moins de 400 px)")
        if any(_overlap(p.rect, r) for r in m.obstacles):
            e.append(f"plateau {i} : chevauche un obstacle")
        if any(_overlap(p.rect, q.rect) for q in m.plateaus[:i]):
            e.append(f"plateau {i} : chevauche un autre plateau")
        if any(_overlap(p.rect, (x - dx, y - 2 * dy, 2 * dx + 1, 4 * dy + 1)) for x, y, dx, dy in m.spawns):
            e.append(f"plateau {i} : sur une arrivée de la horde")
        if any(_inside(x, y, c) for x, y, _ in m.deposits for c in [*p.cliffs(), *p.ramp_rects()]):
            e.append(f"plateau {i} : un gisement est sur sa falaise ou sa rampe")
        if not 1 <= len(p.ramps) <= MAX_RAMPS:
            e.append(f"plateau {i} : de 1 à {MAX_RAMPS} rampes (sans rampe, personne n'y monte)")
        for side in SIDES:
            last = CLIFF
            for at, width in sorted((a, w) for s, a, w in p.ramps if s == side):
                if width < RAMP_MIN or at < last or at + width > p.side_len(side) - CLIFF:
                    e.append(f"plateau {i} : rampe {side} trop étroite (moins de {RAMP_MIN} px), dans un coin ou sur "
                             "une autre rampe")
                last = at + width
    return e


def validate(m: MapDef) -> list[str]:
    """Erreurs de conception d'une carte (liste vide si elle est jouable). Vérifiées au chargement et par les tests."""
    e = []
    W, H = m.size
    if not (MIN_W <= W <= MAX_SIZE and MIN_H <= H <= MAX_SIZE) or W % SIZE_STEP or H % SIZE_STEP:
        e.append(f"size : de {MIN_W} x {MIN_H} à {MAX_SIZE} x {MAX_SIZE} px, en multiples de {SIZE_STEP}")
        return e
    bx, by = m.base
    if not (400 <= bx <= W - 400 and 400 <= by <= H - 400):
        e.append("le QG doit être à au moins 400 px des bords")
    for i, r in enumerate(m.obstacles):
        ox, oy, ow, oh = r
        if ow <= 0 or oh <= 0 or ox < 0 or oy < 0 or ox + ow > W or oy + oh > H:
            e.append(f"obstacle {i} : hors du terrain ou de taille nulle")
        if math.hypot(max(ox - bx, 0, bx - ox - ow), max(oy - by, 0, by - oy - oh)) < 400:
            e.append(f"obstacle {i} : trop près du QG (moins de 400 px)")
    if not m.spawns:
        e.append("il faut au moins un point d'arrivée de la horde (spawns)")
    for i, (x, y, dx, dy) in enumerate(m.spawns):
        if not (0 <= x <= W and 0 <= y <= H) or dx < 0 or dy < 0:
            e.append(f"arrivée {i} : hors du terrain")
        elif any(_inside(x, y, r) for r in m.obstacles):
            e.append(f"arrivée {i} : dans un obstacle")
        elif math.hypot(x - bx, y - by) < 1000:
            e.append(f"arrivée {i} : à moins de 1 000 px du QG")
    for i, (x, y, g) in enumerate(m.deposits):
        if g <= 0 or not (0 <= x <= W and 0 <= y <= H) or any(_inside(x, y, r) for r in m.obstacles):
            e.append(f"gisement {i} : hors du terrain, dans un obstacle ou sans or")
    if len(m.obstacles) > 200 or len(m.spawns) > 32:
        e.append("200 obstacles et 32 arrivées au plus")
    if len(m.paths) > MAX_PATHS:
        e.append(f"{MAX_PATHS} chemins au plus")
    for i, (pts, width) in enumerate(m.paths):
        if not 2 <= len(pts) <= MAX_PATH_POINTS:
            e.append(f"chemin {i} : de 2 à {MAX_PATH_POINTS} points")
        elif not all(0 <= x <= W and 0 <= y <= H for x, y in pts):
            e.append(f"chemin {i} : un point est hors du terrain")
        elif any(math.hypot(b[0] - a[0], b[1] - a[1]) < 1 for a, b in zip(pts, pts[1:], strict=False)):
            e.append(f"chemin {i} : deux points consécutifs confondus")
        if not PATH_W_MIN <= width <= PATH_W_MAX:
            e.append(f"chemin {i} : largeur de {PATH_W_MIN} à {PATH_W_MAX} px")
    if len(m.deposits) > 64:
        e.append("64 gisements au plus")
    if not 0 < m.arc <= 2 * math.pi + 1e-6:
        e.append("sectors.arc : entre 0 et 360 degrés")
    if not 0 <= m.fan <= 1:
        e.append("sectors.fan : entre 0 et 1")
    return e + _validate_plateaus(m)


def reachable(m: MapDef, cell: int = 32, points: list[tuple[float, float]] | None = None) -> list[bool]:
    """Pour chaque arrivée de la horde (ou chaque point de `points`) : un chemin à pied mène-t-il au QG (parcours sur
    une grille de `cell` px où obstacles et falaises bloquent) ? Sinon les monstres à pied resteraient coincés."""
    gw, gh = m.w // cell, m.h // cell
    blocked = [[False] * gw for _ in range(gh)]
    for ox, oy, ow, oh in m.walls:
        for gy in range(max(int(oy // cell), 0), min(int((oy + oh - 1) // cell) + 1, gh)):
            for gx in range(max(int(ox // cell), 0), min(int((ox + ow - 1) // cell) + 1, gw)):
                blocked[gy][gx] = True
    start = (min(int(m.base[1] // cell), gh - 1), min(int(m.base[0] // cell), gw - 1))
    seen = [[False] * gw for _ in range(gh)]
    seen[start[0]][start[1]] = True
    todo = [start]
    while todo:
        y, x = todo.pop()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < gh and 0 <= nx < gw and not seen[ny][nx] and not blocked[ny][nx]:
                seen[ny][nx] = True
                todo.append((ny, nx))
    return [seen[min(int(y // cell), gh - 1)][min(int(x // cell), gw - 1)]
            for x, y in (points if points is not None else [s[:2] for s in m.spawns])]


def plateau_warnings(m: MapDef) -> list[str]:
    """Avertissement : plateau où l'on ne peut pas monter (rampe bouchée par un obstacle, un plateau ou le bord)."""
    mid = [(p.x + p.w / 2, p.y + p.h / 2) for p in m.plateaus]
    return [f"plateau {i} : aucune rampe accessible depuis le QG"
            for i, ok in enumerate(reachable(m, points=mid)) if not ok]


def ore_warnings(m: MapDef, walk: list[float], ring: float, cell: int = 32) -> list[str]:
    """Avertissements (carte jouable quand même) sur les gisements : inaccessible depuis le QG, collé à un obstacle ou
    au bord, aucun à l'abri du QG, trop peu de places pour les ouvriers de départ (tous y commencent).

    `walk` : distance à pied de chaque gisement au QG (inf = aucun chemin) ; `ring` : distance au centre du gisement où
    se tiennent les ouvriers qui piochent ; `cell` : case de navigation (un obstacle est calé sur cette grille)."""
    out = []
    walls = [(ox // cell * cell, oy // cell * cell, (ox + ow) // cell * cell, (oy + oh) // cell * cell)
             for ox, oy, ow, oh in m.walls]
    for i, (x, y, _) in enumerate(m.deposits):
        if not math.isfinite(walk[i]):
            out.append(f"gisement {i} : aucun chemin à pied depuis le QG, personne ne pourra le récolter")
        elif (min(x, y, m.w - x, m.h - y) <= ring
              or any(x1 > x0 and y1 > y0 and math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) <= ring
                     for x0, y0, x1, y1 in walls)):
            out.append(f"gisement {i} : trop près d'un obstacle, d'une falaise ou du bord, des ouvriers n'y auront pas "
                       "leur place (laisser 64 px)")
    bx, by = m.base
    if not any(math.isfinite(d) and math.hypot(x - bx, y - by) <= HOME_DEPOSIT_R
               for d, (x, y, _) in zip(walk, m.deposits, strict=True)):
        out.append(f"aucun gisement accessible à moins de {HOME_DEPOSIT_R:.0f} px du QG : les ouvriers de départ "
                   "seront loin de tout abri")
    else:                                                        # mêmes gisements que World._home_deposit
        places = MINE_SLOTS * sum(d <= min(walk) + HOME_RING for d in walk)
        if places < HOME_PLACES:
            out.append(f"près du QG, {places} places de pioche seulement pour les ouvriers des 4 commandants "
                       f"({MINE_SLOTS} par gisement, {HOME_PLACES} conseillées) : ajouter des gisements à la même "
                       "distance du QG")
    return out


def path_warnings(m: MapDef) -> list[str]:
    """Avertissements (carte jouable quand même) sur les chemins de la horde : chemin qui ne part d'aucune arrivée,
    qui traverse un obstacle, arrivée sans chemin alors que la carte en a."""
    out = []
    walls = m.walls
    for i, (pts, _) in enumerate(m.paths):
        if not any(i in m.path_starts(s) for s in range(len(m.spawns))):
            out.append(f"chemin {i} : son 1er point est à plus de {PATH_SNAP:.0f} px de toute arrivée : personne ne le "
                       "prend")
        crosses = False
        for (ax, ay), (bx, by) in zip(pts, pts[1:], strict=False):
            n = max(2, int(math.hypot(bx - ax, by - ay) // 20) + 2)
            for k in range(n):
                t = k / (n - 1)
                if any(_inside(ax + (bx - ax) * t, ay + (by - ay) * t, r) for r in walls):
                    crosses = True
        if crosses:
            out.append(f"chemin {i} : traverse un obstacle (les monstres y resteront bloqués)")
    if m.paths:
        out += [f"arrivée {s} : aucun chemin ne part d'ici (ses monstres vont au QG par le plus court)"
                for s in range(len(m.spawns)) if not m.path_starts(s)]
    return out


MAX_USER_MAPS = 40                # cartes envoyées en ligne (dossier de données), toutes mains confondues
MAX_MAP_BYTES = 400_000


def user_dir() -> Path:
    """Cartes ENVOYÉES au serveur en marche (sans redéploiement) : dans le dossier de données, donc sur le volume
    Docker en ligne. Les cartes du dépôt (`MAPS_DIR`) priment : une carte envoyée ne peut pas les remplacer."""
    return Path(os.environ.get("DATA_DIR", "data")) / "maps"


def valid_id(map_id: str) -> str:
    if not map_id or len(map_id) > 32 or not all(c.islower() or c.isdigit() or c in "-_" for c in map_id) \
            or not map_id.isascii():
        raise ValueError("identifiant de carte : minuscules, chiffres, - ou _ (32 caractères au plus)")
    return map_id


def find(map_id: str) -> Path | None:
    """Fichier d'une carte du dépôt, sinon d'une carte envoyée ; None si elle n'existe pas (ou si l'identifiant est
    douteux)."""
    try:
        valid_id(map_id)
    except ValueError:
        return None
    for d in (MAPS_DIR, user_dir()):
        if (d / f"{map_id}.json").is_file():
            return d / f"{map_id}.json"
    return None


def load(map_id: str) -> MapDef:
    path = find(map_id)
    if path is None:
        raise ValueError(f"carte inconnue : {map_id!r}")
    return parse(map_id, json.loads(path.read_text(encoding="utf-8")))


def path_for(map_id: str) -> Path:
    """Fichier d'une carte DU DÉPÔT (écriture locale) ; ValueError si l'identifiant n'est pas sûr."""
    return MAPS_DIR / f"{valid_id(map_id)}.json"


def hidden() -> set[str]:
    """Cartes cachées du salon : la carte des tests, plus la variable HIDDEN_MAPS (séparées par des virgules). Elles
    restent chargeables."""
    return {TEST_MAP} | {i.strip() for i in os.environ.get("HIDDEN_MAPS", "").split(",") if i.strip()}


def available() -> list[str]:
    """Identifiants des cartes jouables : dépôt puis envoyées (la carte par défaut d'abord, sauf si cachée)."""
    ids = {p.stem for p in MAPS_DIR.glob("*.json")} | {p.stem for p in user_dir().glob("*.json")}
    return sorted(ids - hidden(), key=lambda i: (i != DEFAULT_MAP, i))


def author_file(map_id: str) -> Path:
    return user_dir() / f"{valid_id(map_id)}.author"


def save_user_map(map_id: str, data: dict, account: int) -> None:
    """Enregistre une carte envoyée par le compte `account` (ValueError si elle est refusée : nom pris, carte du
    dépôt, carte d'un autre joueur, trop de cartes, carte invalide ou trop lourde)."""
    valid_id(map_id)
    if (MAPS_DIR / f"{map_id}.json").is_file():
        raise ValueError("ce nom est celui d'une carte du jeu : choisissez-en un autre")
    parse(map_id, data)
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if len(text.encode("utf-8")) > MAX_MAP_BYTES:
        raise ValueError("carte trop lourde")
    d = user_dir()
    d.mkdir(parents=True, exist_ok=True)
    af = author_file(map_id)
    if (d / f"{map_id}.json").is_file():
        if not af.is_file() or af.read_text().strip() != str(account):
            raise ValueError("cette carte appartient à un autre joueur : choisissez un autre nom")
    elif len(list(d.glob("*.json"))) >= MAX_USER_MAPS:
        raise ValueError("trop de cartes sur le serveur : supprimez-en une")
    (d / f"{map_id}.json").write_text(text, encoding="utf-8")
    af.write_text(str(account))


def delete_user_map(map_id: str, account: int) -> None:
    """Supprime une carte envoyée (seulement par son auteur) ; ValueError sinon."""
    valid_id(map_id)
    f = user_dir() / f"{map_id}.json"
    af = author_file(map_id)
    if not f.is_file():
        raise ValueError("carte inconnue (seules les cartes envoyées se suppriment)")
    if not af.is_file() or af.read_text().strip() != str(account):
        raise ValueError("cette carte n'est pas la vôtre")
    f.unlink()
    af.unlink(missing_ok=True)


def catalog() -> list[dict]:
    """Cartes jouables (id, nom, description, taille, `builtin` = carte du dépôt) pour le salon et l'éditeur ; une carte
    invalide est ignorée (voir les tests)."""
    out = []
    for i in available():
        try:
            out.append({**load(i).info(), "builtin": (MAPS_DIR / f"{i}.json").is_file()})
        except ValueError:
            continue
    return out


CLASSIC = load(TEST_MAP)
