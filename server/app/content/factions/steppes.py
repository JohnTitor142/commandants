"""Clans des steppes : l'ÉLAN (docs/FICHES_FACTIONS.md § 5). Toute l'armée est montée et ne vaut que lancée.

- ÉLAN (jauge « momentum », 0 à 100) : monte tant que le régiment SE DÉPLACE vraiment (marche, recul, harcèlement),
  redescend à l'arrêt.
- TIR PARTHE : un régiment de tireurs arrêté recule de lui-même, sans se retourner, quand un monstre au sol approche.
- HARCELER (ordre, `harass`) : le régiment tourne autour d'un point, à la limite de sa portée. Son trajet est un anneau
  de points de passage praticables, calculé une fois à l'ordre ; en route il s'écarte de la horde (`_steer`), et il fait
  demi-tour là où l'anneau est coupé (falaise, bord de la carte, colonne de monstres).
- FLANCS : dégâts x `UnitDef.flank` contre un monstre frappé à plus de FLANK_ANGLE de sa face.
- Compétences : flèches barbelées (ralenti), fuite feinte (appât), charge du khan (dépense l'élan), lasso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ... import sim
from ..gauges import GAUGE_INDEX
from ..units import FLANK_MULT, FLY, HP, IS_BOSS, KIND_GAUGE, KITE, REACH
from .base import FactionRules

RIDERS = np.isin(KIND_GAUGE, GAUGE_INDEX["momentum"])
# Élan
FULL = 100.0
RISE = 6.0                     # s de déplacement pour une jauge pleine
FALL = 8.0                     # s d'arrêt pour la vider...
GRACE = 0.5                    # ... dont ce répit au début (un recul se fait par petits bonds)
IDLE_TAKEN = 1.25              # dégâts reçus à ZÉRO d'élan (les autres effets sont dans la jauge : content/gauges.py)
# Tir parthe
KITE_R = 110.0                 # px : un monstre au sol à moins de ça du 1er rang -> on recule...
KITE_REACH = 0.7               # ... ou à moins de cette part de la portée, si elle est courte (lasso)
KITE_SPEED = 0.7               # part du pas du régiment, sans se retourner (il continue de tirer)
KITE_MAX = 320.0               # px : au plus à cette distance de la position ordonnée
FLANK_ANGLE = math.pi / 3      # un monstre est pris de flanc si on le frappe à plus de 60° de sa face
# Harceler
RING = 16                      # points de passage de l'anneau
RING_REACH = 0.9               # rayon de l'anneau, en part de la portée...
RING_MIN = 130.0               # ... mais jamais plus serré (px) : un régiment fait 160 px de large
RING_FIT = (1.0, 1.2, 0.8, 1.45, 2.1)   # rayons essayés quand un point tombe sur un obstacle (2,1 : autour du QG)
ARC_MIN = 150.0                # px : arc plus court que ça = pas la place de tourner
EDGE = 90.0                    # px : marge gardée avec le bord de la carte
SAFE_SIDE = 50.0               # px gardés entre la horde et le bout du premier rang
SAFE_REACH = 0.8               # ... sans dépasser cette part de la portée (sinon il ne tirerait plus)
PUSH_STEP, PUSH_MAX = 40.0, 480.0  # px : un point envahi par la horde est repoussé vers l'extérieur, au plus de ça
SENSE = 700.0                  # px : monstres pris en compte autour du régiment
THINK = 4                      # pas entre deux choix de cap
HEADINGS = 24
STALL = 3.0                    # s sans approcher du point suivant avant de faire demi-tour
# Compétences
BARB_SLOW, BARB_TIME = 0.5, 1.5    # flèches barbelées : vitesse des monstres touchés, s après la dernière flèche
BAIT_R, BAIT_TIME = 250.0, 10.0    # fuite feinte
KHAN_R, KHAN_WAIT = 300.0, 5.0     # charge du khan : la horde doit être à moins de ça ; s pour arriver au contact
KHAN_MULT = 2.0                    # dégâts de charge x (1 + 2 x élan / 100)
LASSO_TIME, LASSO_BOSS = 4.0, 0.5
# IA
AI_SEE, AI_CROWD = 650.0, 8    # px autour de son poste, monstres au sol qu'il faut pour que ses tireurs y aillent
AI_MOVE = 160.0                # px : la zone suit la horde quand elle s'est déplacée de ça
AI_KHAN = 50.0                 # élan qu'il faut à l'IA pour lancer la charge du khan
AI_SORTIE = 380.0              # px : ses gardes du khan sortent charger une foule à moins de ça
AI_LEAD = 600.0                # px : une ligne alliée où mener la horde (fuite feinte)

_ANG = np.arange(HEADINGS) * 2 * math.pi / HEADINGS
_UX, _UY = np.cos(_ANG), np.sin(_ANG)


@dataclass
class Harass:
    """Ordre Harceler d'un régiment."""
    x: float                   # centre de la zone
    y: float
    radius: float              # rayon de l'anneau (montré au joueur)
    pts: np.ndarray            # points de passage, dans l'ordre [n, 2]
    loop: bool                 # l'anneau se referme (sinon : aller et retour d'un bout à l'autre)
    i: int                     # point visé
    way: int                   # +1 / -1 : sens
    path: list = field(default_factory=list)   # détour autour d'un obstacle jusqu'au point visé
    goal: tuple[float, float] = (0.0, 0.0)     # point visé, repoussé hors de la horde
    head: float | None = None  # cap choisi (rad)
    best: float = math.inf     # plus petite distance au point visé jusqu'ici...
    stall: float = 0.0         # ... et s sans l'améliorer


class Steppes(FactionRules):
    id = "steppes"

    def __init__(self, world: sim.World):
        super().__init__(world)
        n = len(world.reg_kind)
        self.here = False                          # au moins un régiment monté sur le terrain
        self.last = np.full((n, 2), np.nan)        # centre de chaque régiment au pas précédent
        self.rest = np.zeros(n)                    # s depuis son dernier déplacement
        self.orders: dict[int, Harass] = {}
        self.khan = np.zeros((n, 2))               # charge du khan : multiplicateur (0 = aucune), s restantes
        self.khan_on = np.zeros(n, dtype=bool)     # ... elle a touché
        self.bait_t = np.zeros(sim.CAP)            # monstre appâté jusqu'à ce pas...
        self.bait_r = np.full(sim.CAP, -1, dtype=np.int64)   # ... par ce régiment
        self.bait_xy = np.zeros((sim.CAP, 2))      # ... sa place au dernier contrôle (coincé = il renonce)
        self.baits: dict[int, tuple | None] = {}   # régiment appât -> carte de poursuite (monstres sans vue directe)
        self.barbed = np.zeros(sim.CAP)            # monstre ralenti par une flèche barbelée jusqu'à ce pas

    def new_regiment(self, r: int) -> None:
        self.last[r] = np.nan
        self.rest[r] = 0.0
        self.khan[r], self.khan_on[r] = 0.0, False
        self.orders.pop(r, None)
        self._drop_bait(r)

    def ordered(self, r: int) -> None:
        self.orders.pop(r, None)

    # ------------------------------------------------------------------ à chaque pas
    def update(self, dt: float) -> None:
        w = self.w
        w.reg_kite_t += dt
        mine = RIDERS[w.reg_kind] & ~w.reg_hero & (w.reg_state != sim.REG_EMPTY)
        self.here = bool(mine.any())
        if not self.here:
            self.orders.clear()
            for r in list(self.baits):
                self._drop_bait(r)
            return
        line = mine & (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0)
        for r in [r for r in self.orders if not line[r]]:
            del self.orders[r]
        shooters = np.flatnonzero(line & KITE[w.reg_kind] & ~w.reg_moving & ~w.reg_mixed)
        if len(shooters):
            mons = np.flatnonzero(w.alive & (w.team == 1) & (w.ks[w.kind, FLY] == 0))
            mx, my = w.x[mons], w.y[mons]
            for r in shooters:
                if r in self.orders:
                    self._harass_step(int(r), self.orders[r], dt, mx, my)
                elif len(mons) and not w.reg_hold[r]:
                    self._fall_back(int(r), dt, mx, my)
        self._momentum(mine, line, dt)
        self._khan_step(dt)
        if self.baits:
            self._bait_step(line)

    def _momentum(self, mine: np.ndarray, line: np.ndarray, dt: float) -> None:
        """L'élan suit le déplacement RÉEL du centre du régiment : ni un ordre bloqué, ni être bousculé ne compte."""
        w = self.w
        here = np.stack([w.reg_cx, w.reg_cy], axis=1)
        with np.errstate(invalid="ignore"):
            gone = np.hypot(*(here - self.last).T)
            moved = line & (gone > 0.15 * w.reg_speed * sim.MARCH_SPEED * dt) & (gone > 1e-6)
        self.last = here
        self.rest = np.where(moved, 0.0, self.rest + dt)
        g = w.reg_gauge
        down = np.where(self.rest > GRACE, g - dt * FULL / (FALL - GRACE), g)
        g[mine] = np.clip(np.where(moved, g + dt * FULL / RISE, np.where(line, down, 0.0)), 0.0, FULL)[mine]
        w.f_taken[line & (g <= 0)] *= IDLE_TAKEN

    def _step_of(self, r: int, dt: float) -> float:
        """Pas du bloc (px), comme World._march."""
        w = self.w
        step = (float(w.reg_speed[r]) * float(w.reg_mul[r, 2]) * float(sim.FORM_SPEED[w.reg_form[r]])
                * float(w.f_speed[r]) * sim.MARCH_SPEED * dt)
        return step * sim.STRAGGLE_SLOW if w.reg_lag[r] else step      # ses soldats passent une rampe : il les attend

    def _open(self, x: float, y: float, edge: float = 0.0) -> bool:
        """Terrain où le centre d'un régiment peut se trouver : dans la carte, hors des obstacles et du QG."""
        w = self.w
        return (edge < x < w.w - edge and edge < y < w.h - edge
                and not w.blocked[int(x // sim.CELL), int(y // sim.CELL)]
                and math.hypot(x - w.bx, y - w.by) >= sim.BASE_R + 80)

    def _fall_back(self, r: int, dt: float, mx: np.ndarray, my: np.ndarray) -> None:
        """Tir PARTHE : recule, sans se retourner, du monstre au sol le plus proche ; de biais si le terrain est fermé
        derrière lui. Jamais plus loin que KITE_MAX de la position ordonnée."""
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        keep = min(KITE_R, KITE_REACH * float(w.ks[w.reg_kind[r], REACH]))
        d = np.hypot(mx - cx, my - cy)
        j = int(np.argmin(d))
        if d[j] >= keep:
            return
        away, step = math.atan2(cy - my[j], cx - mx[j]), self._step_of(r, dt) * KITE_SPEED
        for turn in (0.0, 0.7, -0.7, 1.3, -1.3):
            nx, ny = cx + math.cos(away + turn) * step, cy + math.sin(away + turn) * step
            if math.hypot(nx - w.reg_tx[r], ny - w.reg_ty[r]) <= KITE_MAX and self._open(nx, ny):
                w.reg_cx[r], w.reg_cy[r] = nx, ny
                w.reg_kite_t[r] = 0.0
                return

    # ------------------------------------------------------------------ Harceler
    def harass(self, owner: int, regs: list[int], x: float, y: float) -> list[int]:
        """Ordre Harceler autour de (x, y) pour les régiments de TIREURS montés donnés ; les autres l'ignorent. Il dure
        jusqu'à l'ordre suivant. Renvoie ceux qui obéissent ; aucun = le joueur reçoit la raison."""
        w = self.w
        x, y = float(np.clip(x, 0, w.w)), float(np.clip(y, 0, w.h))
        ok = [r for r in dict.fromkeys(regs)
              if 0 <= r < len(w.reg_state) and w.reg_owner[r] == owner and w.reg_state[r] == sim.REG_LINE
              and KITE[w.reg_kind[r]] and not w.reg_mixed[r] and not w.reg_hero[r]]
        done = [r for n, r in enumerate(ok) if self._circle(r, x, y, n / len(ok))]
        if not done:
            w.notify(owner, "Harceler : " + ("pas la place de tourner ici." if ok else
                                              "réservé aux tireurs montés des steppes."))
        w._set_home(done)
        return done

    def _circle(self, r: int, x: float, y: float, share: float) -> bool:
        """Met le régiment r en orbite. `share` (0 à 1) : décalage sur l'anneau, pour que plusieurs se le partagent."""
        w = self.w
        radius = max(RING_MIN, RING_REACH * float(w.ks[w.reg_kind[r], REACH]))
        x = float(np.clip(x, EDGE + radius + 1, w.w - EDGE - radius - 1))    # au bord : le cercle rentre dans la carte
        y = float(np.clip(y, EDGE + radius + 1, w.h - EDGE - radius - 1))
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        arc = self._ring(x, y, radius, cx, cy)
        if arc is None:
            return False
        pts, loop = arc
        n = len(pts)
        i = int(np.argmin(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)))
        way = 1
        if not loop:
            way = 1 if i < n / 2 else -1
        else:                                                # du côté le moins peuplé
            mons = w.monsters_near(x, y, radius + 300.0)
            if len(mons):
                near = [np.hypot(w.x[mons] - px, w.y[mons] - py).min() for px, py in
                        (pts[(i + 3) % n], pts[(i - 3) % n])]
                way = 1 if near[0] >= near[1] else -1
        i += round(share * n) * way
        i = i % n if loop else min(max(i, 0), n - 1)
        self.orders[r] = Harass(x, y, radius, pts, loop, i, way)
        w.reg_moving[r] = w.reg_hold[r] = False
        w.reg_path[r], w.reg_queue[r] = [], []
        w.reg_tx[r], w.reg_ty[r], w.reg_tface[r] = cx, cy, w.reg_face[r]
        w.reg_tfiles[r] = w.reg_files[r]
        w.reg_cover[r] = -1
        w.reg_kite_t[r] = 0.0
        return True

    def _ring(self, x: float, y: float, radius: float, cx: float, cy: float) -> tuple[np.ndarray, bool] | None:
        """Points de passage autour de (x, y), et s'ils font un tour complet. Deux points voisins qu'il faudrait relier
        par un long détour (falaise, long mur) COUPENT l'anneau : on garde le plus grand arc accessible. None = moins de
        trois points."""
        w = self.w
        pts = []
        for k in range(RING):
            a = 2 * math.pi * k / RING
            for f in RING_FIT:
                p = (x + math.cos(a) * radius * f, y + math.sin(a) * radius * f)
                if self._open(*p, EDGE) and w.march_cost[int(p[0] // sim.CELL), int(p[1] // sim.CELL)] > 0:
                    pts.append(p)
                    break
        n = len(pts)
        if n < 3:
            return None

        def joined(a, b):
            path = w._find_path(*a, *b)
            if path is None:
                return False
            way = [a, *path, b]
            walk = sum(math.dist(p, q) for p, q in zip(way, way[1:], strict=False))
            return walk <= 3.0 * math.dist(a, b) + 100.0

        cuts = [k for k in range(n) if not joined(pts[k], pts[(k + 1) % n])]   # coupure entre k et k + 1
        if not cuts:
            arcs = [pts]
        else:
            arcs = []
            for a, b in zip(cuts, cuts[1:] + [cuts[0] + n], strict=True):
                arcs.append([pts[k % n] for k in range(a + 1, b + 1)])
        arcs = [a for a in arcs if len(a) >= 3 and max(math.dist(a[0], p) for p in a) >= ARC_MIN]
        arcs.sort(key=lambda a: (-len(a), min(math.dist(p, (cx, cy)) for p in a)))
        for a in arcs:
            if w._find_path(cx, cy, *min(a, key=lambda p: math.dist(p, (cx, cy)))) is not None:
                return np.array(a), not cuts
        return None

    def _keep(self, r: int) -> float:
        """Distance (px, du centre du 1er rang) à garder avec la horde."""
        w = self.w
        half = sim.form_extent(int(w.reg_form[r]), int(w.reg_files[r]), int(w.reg_alive[r]), float(w.reg_gap[r]))[0] / 2
        return min(half + SAFE_SIDE, SAFE_REACH * float(w.ks[w.reg_kind[r], REACH]))

    def _harass_step(self, r: int, h: Harass, dt: float, mx: np.ndarray, my: np.ndarray) -> None:
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        near = (np.abs(mx - cx) < SENSE) & (np.abs(my - cy) < SENSE)
        nx, ny = mx[near], my[near]
        if h.head is None or (w.tick + r) % THINK == 0:
            self._steer(r, h, cx, cy, nx, ny, dt * THINK)
        if h.head is not None:
            step = self._step_of(r, dt)
            x, y = cx + math.cos(h.head) * step, cy + math.sin(h.head) * step
            if self._open(x, y):
                w.reg_cx[r], w.reg_cy[r] = x, y
            else:
                h.head = None                                # face au terrain : un autre cap au prochain pas
        w.reg_tx[r], w.reg_ty[r] = w.reg_cx[r], w.reg_cy[r]
        w.reg_kite_t[r] = 0.0                                # (l'IA ne le rappelle pas à son poste)
        # Il regarde la horde s'il y en a une à portée, sinon la zone : tout le premier rang tire
        fx, fy = h.x, h.y
        if len(nx):
            d = np.hypot(nx - cx, ny - cy)
            close = d < 1.3 * float(w.ks[w.reg_kind[r], REACH])
            if close.any():
                fx, fy = float(nx[close].mean()), float(ny[close].mean())
        face = float(w.reg_face[r])
        diff = (math.atan2(fy - cy, fx - cx) - face + math.pi) % (2 * math.pi) - math.pi
        turn = float(w.reg_turn[r]) * dt
        w.reg_face[r] = w.reg_tface[r] = face + max(-turn, min(turn, diff))

    def _advance(self, h: Harass) -> None:
        """Point suivant de l'anneau ; au bout d'un arc, demi-tour."""
        n = len(h.pts)
        if h.loop:
            h.i = (h.i + h.way) % n
        else:
            if not 0 <= h.i + h.way < n:
                h.way = -h.way
            h.i += h.way
        h.path, h.best, h.stall = [], math.inf, 0.0

    def _pushed(self, h: Harass, keep: float, nx: np.ndarray, ny: np.ndarray) -> tuple[float, float] | None:
        """Point visé, repoussé vers l'extérieur tant que la horde le tient. None = la horde barre le passage."""
        px, py = h.pts[h.i]
        if not len(nx):
            return float(px), float(py)
        d = math.hypot(px - h.x, py - h.y) + 1e-9
        ux, uy = (px - h.x) / d, (py - h.y) / d
        off = np.arange(0.0, PUSH_MAX + 1, PUSH_STEP)
        qx, qy = px + ux * off, py + uy * off
        free = np.hypot(qx[:, None] - nx[None, :], qy[:, None] - ny[None, :]).min(axis=1) > keep + 20.0
        for k in np.flatnonzero(free):
            if self._open(float(qx[k]), float(qy[k]), EDGE / 2):
                return float(qx[k]), float(qy[k])
        return None

    def _steer(self, r: int, h: Harass, cx: float, cy: float, nx: np.ndarray, ny: np.ndarray, dt: float) -> None:
        """Choix du cap : vers le point suivant de l'anneau, en gardant ses distances avec la horde, les obstacles et
        les autres régiments."""
        w = self.w
        keep = self._keep(r)
        for _ in range(3):                                   # point atteint : au suivant
            goal = self._pushed(h, keep, nx, ny)
            if goal is None:                                 # barré par la horde : demi-tour
                h.way = -h.way
                self._advance(h)
                goal = self._pushed(h, keep, nx, ny)
                if goal is None:                             # des deux côtés : il s'éloigne d'elle
                    j = int(np.argmin(np.hypot(nx - cx, ny - cy)))
                    away = math.atan2(cy - ny[j], cx - nx[j])
                    goal = (cx + 200 * math.cos(away), cy + 200 * math.sin(away))
                break
            if math.hypot(goal[0] - cx, goal[1] - cy) > 45.0:
                break
            self._advance(h)
        far = math.hypot(goal[0] - cx, goal[1] - cy)
        if far < h.best - 4.0:
            h.best, h.stall = far, 0.0
        else:
            h.stall += dt
            if h.stall >= STALL:
                h.way = -h.way
                self._advance(h)
        if goal != h.goal or not h.path:
            h.path = [] if sim._line_clear(w.plain_cost, cx, cy, *goal) else w._find_path(cx, cy, *goal) or []
        h.goal = goal
        while h.path and math.hypot(h.path[0][0] - cx, h.path[0][1] - cy) < 24.0:
            h.path.pop(0)
        ax, ay = h.path[0] if h.path else goal
        want = math.atan2(ay - cy, ax - cx)
        # Note de chaque cap possible : vers le but, sans zigzag...
        score = np.cos(_ANG - want)
        if h.head is not None:
            score += 0.25 * np.cos(_ANG - h.head)
        # ... pas dans un obstacle (cases lues jusqu'à 96 px devant)...
        for d in (96.0, 80.0, 64.0, 48.0, 32.0, 16.0):
            qx, qy = cx + _UX * d, cy + _UY * d
            i = np.clip((qx // sim.CELL).astype(np.int64), 0, w.cols - 1)
            j = np.clip((qy // sim.CELL).astype(np.int64), 0, w.rows - 1)
            shut = (w.blocked[i, j] | (qx < 20) | (qy < 20) | (qx > w.w - 20) | (qy > w.h - 20)
                    | (np.hypot(qx - w.bx, qy - w.by) < sim.BASE_R + 80))
            score[shut] -= 8.0 if d <= 32 else 0.6 if len(nx) else 0.25
        # ... loin de la horde (le danger tout proche pèse le plus)...
        if len(nx):
            for d, weight in ((25.0, 4.0), (70.0, 2.5), (130.0, 1.2)):
                qx, qy = cx + _UX * d, cy + _UY * d
                gap = np.hypot(qx[:, None] - nx[None, :], qy[:, None] - ny[None, :]).min(axis=1)
                score -= weight * np.maximum(0.0, 1.0 - gap / keep)
        # ... et pas à travers les autres régiments
        o = np.flatnonzero((w.reg_state == sim.REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero)
        o = o[(o != r) & (np.hypot(w.reg_cx[o] - cx, w.reg_cy[o] - cy) < 260)]
        if len(o):
            gap = np.hypot((cx + _UX * 70)[:, None] - w.reg_cx[o][None, :],
                           (cy + _UY * 70)[:, None] - w.reg_cy[o][None, :])
            score -= 0.8 * np.maximum(0.0, 1.0 - gap / 150.0).max(axis=1)
        k = int(np.argmax(score))
        h.head = want if math.cos(_ANG[k] - want) > math.cos(math.pi / HEADINGS) else float(_ANG[k])

    # ------------------------------------------------------------------ coups portés
    def strike(self, atk: np.ndarray, target: np.ndarray, boost: np.ndarray) -> None:
        """Monstres pris de flanc ou de dos : dégâts en plus ; flèches barbelées : monstres touchés ralentis."""
        if not self.here:
            return
        w = self.w
        k = w.kind[atk]
        fl = np.flatnonzero(FLANK_MULT[k] > 1.0)
        if len(fl):
            boost[fl] *= self.flank_bonus(atk[fl], target[fl])
        barb = self._barbing()
        if barb.any():
            t = np.unique(target[barb[w.reg[atk]]])
            if len(t):
                w.slow_units(t, BARB_SLOW, BARB_TIME)
                self.barbed[t] = w.tick + BARB_TIME * sim.TICK_RATE

    def _barbing(self) -> np.ndarray:
        w = self.w
        return (w.reg_kind == sim.HUNTER) & (w.reg_buff > 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_mixed

    def flank_bonus(self, a: np.ndarray, t: np.ndarray) -> np.ndarray:
        """Multiplicateur de dégâts de chaque attaquant `a` contre sa cible `t` : FLANK_MULT de son type si la cible est
        frappée à plus de FLANK_ANGLE de sa face (elle se bat contre un autre, ou fuit), 1 sinon."""
        w = self.w
        ang = np.abs((np.arctan2(w.y[a] - w.y[t], w.x[a] - w.x[t]) - w.face[t] + np.pi) % (2 * np.pi) - np.pi)
        return np.where(ang > FLANK_ANGLE, FLANK_MULT[w.kind[a]], 1.0)

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        if self.here:                                        # numéros d'unités réutilisés
            self.bait_t[dead] = self.barbed[dead] = 0.0

    # ------------------------------------------------------------------ compétences
    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        return {"feint": self._feint, "khan_charge": self._khan, "lasso": self._lasso}[a.id](r)

    def _khan(self, r: int) -> dict | str:
        """Charge du khan : l'élan est dépensé, et la charge qui touche dans les KHAN_WAIT s frappe plus fort."""
        w = self.w
        if not len(w.monsters_near(float(w.reg_cx[r]), float(w.reg_cy[r]), KHAN_R)):
            return "aucun monstre à moins de 300 px"
        power = 1.0 + KHAN_MULT * float(w.reg_gauge[r]) / FULL
        self.khan[r], self.khan_on[r] = (power, KHAN_WAIT), False
        w.reg_gauge[r], w.reg_cran[r] = 0.0, 0
        return {"power": round(power, 1), "ang": round(float(w.reg_face[r]), 2)}

    def _khan_step(self, dt: float) -> None:
        w = self.w
        contact = getattr(w, "_contact", self.khan_on)       # (absent avant le premier pas)
        for r in np.flatnonzero(self.khan[:, 0] > 0):
            if not self.khan_on[r] and contact[r]:           # au contact : elle part, même sans course d'élan
                self.khan_on[r] = True
                self.khan[r, 1] = w.reg_charge[r] = sim.CHARGE_TIME
                w.reg_morale[r] = min(w.reg_max_morale[r], w.reg_morale[r] + sim.CHARGE_MORALE)
            self.khan[r, 1] -= dt
            if self.khan[r, 1] <= 0 or w.reg_state[r] != sim.REG_LINE:
                self.khan[r], self.khan_on[r] = 0.0, False
            elif self.khan_on[r]:
                w.f_atk[r] *= self.khan[r, 0]

    def _lasso(self, r: int) -> dict | str:
        """Lasso : immobilise le plus gros monstre à portée du premier rang (un boss : ralenti)."""
        w = self.w
        reach = float(w.ks[w.reg_kind[r], REACH])
        mons = w.monsters_along(*w._front_line(r), reach)
        mons = mons[w.ice_t[mons] <= 0]                      # deux régiments ne prennent pas le même
        if not len(mons):
            return "aucun monstre à portée"
        u = int(mons[np.lexsort((w.hp[mons], w.ks[w.kind[mons], HP]))[-1]])
        w.freeze_units(np.array([u]), LASSO_TIME, LASSO_BOSS)
        return {"lasso": [round(float(w.x[u])), round(float(w.y[u]))], "unit": u, "secs": LASSO_TIME,
                "boss": bool(IS_BOSS[w.kind[u]])}

    # ------------------------------------------------------------------ fuite feinte (appât)
    def _feint(self, r: int) -> dict | str:
        """Les monstres proches prennent ce régiment pour cible : ils quittent leur chemin, et leur adversaire."""
        w = self.w
        mons = w.monsters_near(float(w.reg_cx[r]), float(w.reg_cy[r]), BAIT_R)
        if not len(mons):
            return "aucun monstre à moins de 250 px"
        self.bait_t[mons] = w.tick + BAIT_TIME * sim.TICK_RATE
        self.bait_r[mons] = r
        self.bait_xy[mons, 0], self.bait_xy[mons, 1] = w.x[mons], w.y[mons]
        self.baits[r] = None
        if int(w.reg_owner[r]) not in w.humans and (a := self._shelter(r)) is not None:      # l'IA mène la horde...
            f = float(w.reg_face[a])                                             # ... derrière la ligne alliée
            w._send(r, float(np.clip(w.reg_cx[a] - 170 * math.cos(f), 50, w.w - 50)),
                    float(np.clip(w.reg_cy[a] - 170 * math.sin(f), 50, w.h - 50)), f, int(w.reg_files[r]))
        return {"bait": BAIT_R, "n": len(mons)}

    def _drop_bait(self, r: int) -> None:
        if self.baits.pop(r, 0) != 0:
            self.bait_t[self.bait_r == r] = 0.0

    def _baited(self) -> np.ndarray:
        w = self.w
        return w.alive & (w.team == 1) & (self.bait_t > w.tick)

    def _bait_step(self, line: np.ndarray) -> None:
        """Fin de l'appât : régiment débandé, ou monstre COINCÉ (une ligne lui barre la route) : il se bat à nouveau."""
        w = self.w
        for r in [r for r in self.baits if not line[r]]:
            self._drop_bait(r)
        on = self._baited()
        self.bait_t[~on] = 0.0
        if w.tick % 10 == 0:
            m = np.flatnonzero(on)
            gone = np.hypot(w.x[m] - self.bait_xy[m, 0], w.y[m] - self.bait_xy[m, 1])
            stuck = (gone < 0.25 * w.ks[w.kind[m], sim.SPEED] * w.slow[m] * 0.5) & (w.anim[m] != sim.ANIM_ATTACK)
            self.bait_t[m[stuck]] = 0.0
            self.bait_xy[m, 0], self.bait_xy[m, 1] = w.x[m], w.y[m]
        live = set(np.unique(self.bait_r[self.bait_t > w.tick]).tolist())
        for r in [r for r in self.baits if r not in live]:
            del self.baits[r]
            w.reg_kite_t[r] = 0.0                            # (l'IA attend un peu avant de rentrer à son poste)

    def aim_monsters(self, mons: np.ndarray, target: np.ndarray) -> None:
        """Un monstre appâté ne frappe que son appât."""
        if self.baits:
            other = (self.bait_t[mons] > self.w.tick) & (target >= 0) & (self.w.reg[target] != self.bait_r[mons])
            target[other] = -1

    def steer_monsters(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> None:
        """Un monstre appâté court vers son appât : tout droit s'il le voit (ou s'il vole), sinon en faisant le tour."""
        if not self.baits:
            return
        w = self.w
        on = np.flatnonzero(self.bait_t[mons] > w.tick)
        fly = w.ks[w.kind[mons[on]], FLY] > 0
        r = self.bait_r[mons[on]]
        px, py, qx, qy = w.x[mons[on]], w.y[mons[on]], w.reg_cx[r], w.reg_cy[r]
        seen = fly | (sim._clear_part(w.blocked, px, py, qx, qy) >= 1.0)
        dx[on[seen]], dy[on[seen]] = (qx - px)[seen], (qy - py)[seen]
        for b in np.unique(r[~seen]):
            k = np.flatnonzero(~seen & (r == b))
            if self.baits.get(int(b)) is None or w.tick % sim.CHASE_EVERY == 0:
                men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == b))
                self.baits[int(b)] = w._chase_map(px[k], py[k], men, high_only=False)
            if self.baits[int(b)] is not None:
                ok, gx, gy = w._descend(self.baits[int(b)], px[k], py[k])
                dx[on[k[ok]]], dy[on[k[ok]]] = gx, gy

    # ------------------------------------------------------------------ IA
    def _shelter(self, r: int) -> int | None:
        """Ligne de mêlée alliée DERRIÈRE le régiment (du côté opposé à la horde), à moins de AI_LEAD."""
        w = self.w
        mons = w.monsters_near(float(w.reg_cx[r]), float(w.reg_cy[r]), BAIT_R)
        if not len(mons):
            return None
        hx, hy = float(w.x[mons].mean()), float(w.y[mons].mean())
        o = np.flatnonzero((w.reg_state == sim.REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero & ~w.reg_moving
                           & (w.ks[w.reg_kind, REACH] < 60) & (w.reg_kind != sim.LIGHTLANCER))
        d = np.hypot(w.reg_cx[o] - w.reg_cx[r], w.reg_cy[o] - w.reg_cy[r])
        mine = math.hypot(w.reg_cx[r] - hx, w.reg_cy[r] - hy)
        ok = (d < AI_LEAD) & (np.hypot(w.reg_cx[o] - hx, w.reg_cy[o] - hy) > mine + 60)
        return int(o[ok][np.argmin(d[ok])]) if ok.any() else None

    def ai_aim(self, r: int, a) -> bool | None:
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        if a.id == "khan_charge":
            return w.reg_gauge[r] >= AI_KHAN and len(w.monsters_near(cx, cy, 120.0)) >= AI_CROWD
        if a.id == "lasso":                                  # pas pour un rat
            mons = w.monsters_along(*w._front_line(r), float(w.ks[w.reg_kind[r], REACH]))
            return bool((w.ks[w.kind[mons], HP] >= w.ks[sim.ORC, HP]).any())
        return len(w.monsters_near(cx, cy, BAIT_R)) >= AI_CROWD and self._shelter(r) is not None

    def ai(self, mask: np.ndarray) -> None:
        """Ses tireurs de la ligne harcèlent la tête de la horde quand elle approche de leur poste ; ses gardes du khan
        sortent la charger puis rentrent (World._update_ai les ramène)."""
        w = self.w
        if not self.here:
            return
        free = np.flatnonzero(mask & RIDERS[w.reg_kind] & ~w.reg_mixed & ~w.reg_moving & (w.reg_cover < 0))
        if not len(free):
            return
        mons = np.flatnonzero(w.alive & (w.team == 1) & (w.ks[w.kind, FLY] == 0))
        mx, my = w.x[mons], w.y[mons]
        for r in free:
            r = int(r)
            if r in self.baits:
                w.reg_kite_t[r] = 0.0                        # il reste près de la ligne alliée tant qu'on le poursuit
                continue
            d = np.hypot(mx - w.home_x[r], my - w.home_y[r])
            if KITE[w.reg_kind[r]]:
                guard = math.hypot(w.home_x[r] - w.bx, w.home_y[r] - w.by) < sim.GUARD_R + 60      # garde du QG
                if guard or w.reg_reserve[r] != sim.POST_LINE:
                    continue
                if np.count_nonzero(d < AI_SEE) < AI_CROWD:
                    self.orders.pop(r, None)                 # plus rien : il rentrera à son poste
                    continue
                head = np.argsort(d)[:25]
                x, y = float(mx[head].mean()), float(my[head].mean())
                h = self.orders.get(r)
                if h is None or math.hypot(h.x - x, h.y - y) > AI_MOVE:
                    self._circle(r, x, y, 0.0)
            elif w.reg_kind[r] == sim.KHESHIG and w.reg_cd[r, 0] <= 0 and w.reg_reserve[r] == sim.POST_LINE:
                near = d < AI_SORTIE
                if np.count_nonzero(near) >= AI_CROWD and d.min() > 100:
                    x, y = float(mx[near].mean()), float(my[near].mean())
                    if self._open(x, y):
                        w._send(r, x, y, math.atan2(y - w.reg_cy[r], x - w.reg_cx[r]), int(w.reg_files[r]))

    # ------------------------------------------------------------------ réseau
    def state(self) -> dict:
        """`harass` : zones en cours {régiment: [x, y, rayon]} ; `baited`, `barbed` : monstres appâtés, ralentis."""
        if not self.here and not self.orders:
            return {}
        w = self.w
        out = {"harass": {r: [round(h.x), round(h.y), round(h.radius)] for r, h in self.orders.items()}}
        for name, until in (("baited", self.bait_t), ("barbed", self.barbed)):
            ids = np.flatnonzero((until > w.tick) & w.alive & (w.team == 1))
            if len(ids):
                out[name] = ids[:300].tolist()
        return out

    def info(self) -> dict:
        w = self.w
        return {"harass": {"kinds": np.flatnonzero(KITE).tolist(),
                           "radius": [round(max(RING_MIN, RING_REACH * float(v))) for v in w.ks[KITE, REACH]]}}
