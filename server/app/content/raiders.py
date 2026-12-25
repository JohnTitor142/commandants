"""Monstres qui s'en prennent aux murailles (25/12/2026, docs/FICHES_BESTIAIRE.md étape 2).

- SAPEUR GOBELIN : il porte un baril de poudre, ignore les soldats et court vers l'ouvrage (mur, porte, tour) le plus
  proche ; sans ouvrage en vue, vers le château. Au contact, mèche de FUSE s, puis l'ouvrage perd BLAST_WORK PV. Tué
  en route, il saute sur place (au pied d'un ouvrage, celui-ci perd la moitié). Dans tous les cas, l'explosion blesse
  tout le monde autour, la horde aussi.
- RÔDEUR : il cherche les TIREURS et bondit par-dessus les rangs qui les protègent (LEAP px, toutes les LEAP_REST s).
  Retombé, il est fragile (FRAIL). Il ne saute jamais par-dessus une muraille ni dessus.
- BALISTE ORQUE : elle s'arrête à STAND px d'un ouvrage ou d'un régiment immobile et tire toutes les BOLT_EVERY s ; la
  zone touchée est annoncée BOLT_WARN s avant. Les ouvrages d'abord. Elle ne tire ni à moins de BOLT_MIN px, ni
  quand on la frappe : il faut aller la chercher.

Combien, et à partir de quelle vague : `mobs.FIRST`. État par unité, remis à zéro quand le numéro ressert."""
from __future__ import annotations

import math

import numpy as np

from .bossattacks import damage_for
from .buildings import TOWER, WALLS
from .scores import N_SRC, TOWER_SRC
from .units import HERO_KIND, HP, KIND_INDEX, REACH

SAPPER, PROWLER, BALLISTA = (KIND_INDEX[k] for k in ("gobsapper", "prowler", "orcballista"))
DEAF = (SAPPER, BALLISTA)                              # ne se laissent pas détourner par les soldats
LOOK_EVERY = 5                                         # pas entre deux choix de cible
WORKS = (*WALLS, TOWER)

SCENT, FUSE, TOUCH = 900.0, 1.5, 24.0                  # Sapeur : px, s, px entre lui et le bord de l'ouvrage
BLAST_R, BLAST_WORK = 65.0, 800.0                      # px, PV de l'ouvrage
BLAST_MEN, BLAST_HORDE = 9.0, 70.0                     # dégâts aux soldats et à la horde (x réglages de la partie)

HUNT, LEAP, LEAP_MIN, LEAP_REST = 420.0, 160.0, 45.0, 8.0     # Rôdeur
LEAP_SPEED = 150.0                                     # px/s (la limite du protocole est à 159)
FRAIL, FRAIL_TIME = 1.5, 5.0                           # retombé au milieu des rangs : dégâts reçus x, s
LAND = 14.0                                            # px : il retombe à côté de sa proie

STAND, BOLT_EVERY, BOLT_WARN = 500.0, 6.0, 2.0         # Baliste
BOLT_R, BOLT_MEN, BOLT_WORK = 50.0, 0.15, 300.0        # px, part des PV max, PV de l'ouvrage
BOLT_MIN, GRIPPED = 150.0, 60.0                        # px : trop près pour viser ; soldat au contact


class Raiders:
    def __init__(self, world) -> None:
        n = len(world.alive)
        self.w = world
        self.fuse = np.full(n, -1.0)                   # sapeur : s de mèche restantes (-1 = éteinte)
        self.goal = np.full(n, -1, dtype=np.int64)     # sapeur : ouvrage visé ; rôdeur : tireur visé
        self.leap = np.zeros(n)                        # rôdeur : s de vol restantes
        self.rest = np.zeros(n)                        # … s avant le prochain bond ; baliste : s avant le prochain tir
        self.stand = np.zeros(n, dtype=bool)           # baliste arrêtée, une cible à portée
        self.ux, self.uy = np.zeros(n), np.zeros(n)    # direction du bond ou du tir
        self.inside = np.zeros(n, dtype=bool)          # rôdeur retombé au milieu des rangs
        self.bolts: list[dict] = []                    # carreaux annoncés, pas encore tombés
        self.late: list[tuple] = []                    # barils qui sautent à la fin du pas
        self.any = False

    def reset(self, units) -> None:
        self.fuse[units] = self.goal[units] = -1
        self.leap[units] = self.rest[units] = 0.0
        self.stand[units] = self.inside[units] = False

    def _live(self, kind: int) -> np.ndarray:
        w = self.w
        return np.flatnonzero((w.kind == kind) & w.alive & (w.team == 1))

    # --- à chaque pas, avant le choix des cibles
    def step(self, dt: float, sold: np.ndarray) -> None:
        w = self.w
        sappers, prowlers, engines = self._live(SAPPER), self._live(PROWLER), self._live(BALLISTA)
        self.any = bool(len(sappers) or len(prowlers) or len(engines))
        self._land_bolts(dt, sold)
        if not self.any:
            return
        look = w.tick % LOOK_EVERY == 0
        works = np.flatnonzero(np.isin(w.b_type, WORKS) & (w.b_prog >= 1.0)) if len(sappers) or len(engines) else None
        if len(sappers):
            self._sap(sappers, works, dt, look)
        if len(prowlers):
            self._hunt(prowlers, sold, dt, look)
        if len(engines):
            self._shoot(engines, works, sold, dt)

    # --- ce que la simulation demande
    def deaf(self, mons: np.ndarray) -> np.ndarray:
        """Ceux que les soldats ne détournent pas de leur route."""
        return np.isin(self.w.kind[mons], DEAF)

    def idle_hands(self, mons: np.ndarray) -> np.ndarray:
        """Ceux qui ne frappent personne : le sapeur, le rôdeur en plein bond."""
        return (self.w.kind[mons] == SAPPER) | (self.leap[mons] > 0)

    def held(self, units: np.ndarray) -> np.ndarray:
        """Sapeur penché sur sa mèche, baliste en batterie : la foule ne les déplace pas."""
        return (self.fuse[units] >= 0) | self.stand[units]

    def airborne(self, units: np.ndarray) -> np.ndarray:
        return self.leap[units] > 0

    def steer(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> None:
        """Sapeur : droit sur son ouvrage. Rôdeur : droit sur son tireur. Sans chemin tracé, sapeur et baliste suivent
        la carte qui mène au château, pas celle qui mène aux soldats."""
        w = self.w
        if not self.any:
            return
        if not w.paths_mode:
            k = np.flatnonzero(self.deaf(mons))
            dx[k], dy[k] = w.toward_hq(w.x[mons[k]], w.y[mons[k]])
        k = np.flatnonzero((self.goal[mons] >= 0) & (w.kind[mons] == SAPPER))
        g = self.goal[mons[k]]
        dx[k], dy[k] = w.b_x[g] - w.x[mons[k]], w.b_y[g] - w.y[mons[k]]
        k = np.flatnonzero((self.goal[mons] >= 0) & (w.kind[mons] == PROWLER))
        g = self.goal[mons[k]]
        dx[k], dy[k] = w.x[g] - w.x[mons[k]], w.y[g] - w.y[mons[k]]

    def pose(self, mons: np.ndarray, idle: int, attack: int) -> None:
        """Orientation et animation de ceux qui sautent, allument leur mèche ou visent."""
        w = self.w
        if not self.any:
            return
        k = mons[self.leap[mons] > 0]
        w.anim[k] = attack
        k = np.r_[k, mons[self.stand[mons]]]
        w.face[k] = np.arctan2(self.uy[k], self.ux[k])
        w.anim[mons[self.fuse[mons] >= 0]] = attack
        k = mons[self.stand[mons]]
        w.anim[k] = np.where(self.rest[k] >= BOLT_EVERY - BOLT_WARN, attack, idle)

    # --- sapeur
    def _sap(self, u: np.ndarray, works: np.ndarray, dt: float, look: bool) -> None:
        w = self.w
        g = self.goal[u]
        gone = (g >= 0) & ~np.isin(g, works)
        self.goal[u[gone]] = -1
        self.fuse[u[gone]] = -1.0                      # l'ouvrage est tombé avant : il repart
        if look:
            free = u[self.fuse[u] < 0]
            self.goal[free] = -1
            if len(works) and len(free):
                dx, dy = w.b_x[works] - w.x[free][:, None], w.b_y[works] - w.y[free][:, None]
                d = np.hypot(dx, dy)
                i = d.argmin(axis=1)
                near = np.flatnonzero(d[np.arange(len(free)), i] <= SCENT)
                b = works[i[near]]
                k = free[near]
                seen = w.clear_view(w.x[k], w.y[k], w.b_x[b], w.b_y[b])
                self.goal[k[seen]] = b[seen]
        k = u[(self.goal[u] >= 0) & (self.fuse[u] < 0) & (w.ice_t[u] <= 0)]
        g = self.goal[k]
        for s in k[self._at_foot(k, g)].tolist():
            self.fuse[s] = FUSE
            self._say(s, "fuse", FUSE)
        lit = u[(self.fuse[u] >= 0) & (w.ice_t[u] <= 0)]
        self.fuse[lit] = np.maximum(0.0, self.fuse[lit] - dt)         # (à 0 : `fallen`, à la fin des coups du pas)

    def _at_foot(self, units: np.ndarray, works: np.ndarray) -> np.ndarray:
        w = self.w
        d = np.hypot(w.b_x[works] - w.x[units], w.b_y[works] - w.y[units])
        return d <= np.where(w.b_type[works] == TOWER, 24.0, 16.0) + TOUCH

    def _say(self, s: int, stage: str, secs: float = 0.0) -> None:
        w = self.w
        w.emit_fx({"t": "sapper", "stage": stage, "u": s, "x": round(float(w.x[s])), "y": round(float(w.y[s])),
                   "secs": secs, "r": BLAST_R})

    def fallen(self, dead: np.ndarray, atk: np.ndarray, s_target: np.ndarray) -> None:
        """Après les coups du pas : les sapeurs au bout de leur mèche sont ajoutés aux morts (`dead`), et le baril de
        chaque sapeur mort sautera (`burst`), au compte de qui l'a abattu ou du propriétaire de l'ouvrage."""
        w = self.w
        if not self.any:
            return
        for s in self._live(SAPPER).tolist():
            owner, src = 0, TOWER_SRC
            if self.fuse[s] == 0.0 and not dead[s]:
                b = int(self.goal[s])
                owner = max(0, int(w.b_owner[b]))
                dead[s] = True
                w.hit_building(b, BLAST_WORK)
            elif not dead[s]:
                continue
            elif (b := int(self.goal[s])) >= 0 and self._at_foot(np.array([s]), np.array([b]))[0]:
                w.hit_building(b, BLAST_WORK / 2)
            if len(k := atk[s_target[atk] == s]):
                owner, src = int(w.reg_owner[w.reg[k[0]]]), int(w.kind[k[0]])
            elif w.spell_by[s] >= 0:
                owner, src = int(w.spell_by[s]), int(w.spell_src[s]) % N_SRC if w.spell_src[s] >= 0 else TOWER_SRC
            self._say(s, "boom")
            self.late.append((float(w.x[s]), float(w.y[s]), owner, src))

    def burst(self) -> None:
        """Les barils sautent : horde et soldats autour (pas ceux qu'un mur protège), dégâts comptés au pas suivant."""
        w = self.w
        for x, y, owner, src in self.late:
            near = np.flatnonzero(w.alive & (np.hypot(w.x - x, w.y - y) <= BLAST_R))
            foes = near[w.team[near] == 1]
            if len(foes):
                w.hit_units(owner, foes, BLAST_HORDE * w.mob_hp, src, raw=True)
            men = near[(w.team[near] == 0) & ~w.u_air[near]]
            if w.ramparts.any and len(men):
                x0, y0 = np.full(len(men), x), np.full(len(men), y)
                men = men[~w.on_wall(men) & (w.ramparts.part(x0, y0, w.x[men], w.y[men]) >= 1.0)]
            w.aoe_dmg[men] += BLAST_MEN * w.mob_dps
            w.aoe_hit = True
        self.late.clear()

    # --- rôdeur
    def _hunt(self, u: np.ndarray, sold: np.ndarray, dt: float, look: bool) -> None:
        w = self.w
        self.rest[u] = np.maximum(0.0, self.rest[u] - dt)
        flying = self.leap[u] > 0
        self.leap[u] = np.maximum(0.0, self.leap[u] - dt)
        down = u[flying & (self.leap[u] <= 0)]
        self.inside[down] = True
        w.weaken_units(down, FRAIL, FRAIL_TIME)
        g = self.goal[u]
        lost = (g >= 0) & ~(w.alive[np.maximum(g, 0)] & (w.team[np.maximum(g, 0)] == 0))
        self.goal[u[lost]] = -1
        if look:
            free = u[self.leap[u] <= 0]
            self.goal[free] = -1
            prey = sold[(w.ks[w.kind[sold], REACH] >= 60) & (w.kind[sold] != HERO_KIND)]
            prey = prey[(w.reg_state[w.reg[prey]] == 0) & ~w.on_wall(prey)]
            if len(prey) and len(free):
                d = np.hypot(w.x[free][:, None] - w.x[prey], w.y[free][:, None] - w.y[prey])
                i = d.argmin(axis=1)
                ok = np.flatnonzero(d[np.arange(len(free)), i] <= HUNT)
                k, v = free[ok], prey[i[ok]]
                seen = w.clear_view(w.x[k], w.y[k], w.x[v], w.y[v])
                if w.ramparts.any:
                    seen &= w.ramparts.part(w.x[k], w.y[k], w.x[v], w.y[v]) >= 1.0
                self.goal[k[seen]] = v[seen]
        ready = u[(self.goal[u] >= 0) & (self.leap[u] <= 0) & (self.rest[u] <= 0) & (w.ice_t[u] <= 0)
                  & (w.kb_t[u] <= 0) & (w.taunt_t[u] <= 0)]
        g = self.goal[ready]
        d = np.hypot(w.x[g] - w.x[ready], w.y[g] - w.y[ready])
        for r, v, far in zip(ready.tolist(), g.tolist(), d.tolist(), strict=True):
            if not LEAP_MIN <= far <= LEAP + LAND:
                continue
            ux, uy = float(w.x[v] - w.x[r]) / far, float(w.y[v] - w.y[r]) / far
            run = far - LAND
            x, y = float(w.x[r]), float(w.y[r])
            if w.solid_at(x + ux * run, y + uy * run) or w.ramparts.crossed(x, y, x + ux * run, y + uy * run):
                continue
            secs = run / LEAP_SPEED
            self.ux[r], self.uy[r], self.leap[r], self.rest[r] = ux, uy, secs, LEAP_REST
            w.emit_fx({"t": "prowl", "u": r, "x": round(x), "y": round(y), "tx": round(x + ux * run),
                       "ty": round(y + uy * run), "secs": round(secs, 2)})
        k = u[self.leap[u] > 0]
        cut = k[w.ice_t[k] > 0]
        self.leap[cut] = 0.0                           # gelé en plein bond : il tombe là
        self.inside[cut] = True
        k = k[w.ice_t[k] <= 0]
        w.kb_vx[k], w.kb_vy[k], w.kb_t[k] = self.ux[k] * LEAP_SPEED, self.uy[k] * LEAP_SPEED, dt * 1.5

    # --- baliste
    def _shoot(self, u: np.ndarray, works: np.ndarray, sold: np.ndarray, dt: float) -> None:
        w = self.w
        self.rest[u] = np.maximum(0.0, self.rest[u] - dt)
        if len(sold):                                  # des soldats sont sur elle : clouée sur place, elle ne tire plus
            near = u[np.hypot(w.x[u][:, None] - w.x[sold], w.y[u][:, None] - w.y[sold]).min(axis=1) <= GRIPPED]
            self.stand[near] = True
            self.rest[near] = np.maximum(self.rest[near], 1.0)
        ready = u[(self.rest[u] <= 0) & (w.ice_t[u] <= 0)]
        if not len(ready):
            return
        regs = np.unique(w.reg[sold]) if len(sold) else np.zeros(0, dtype=np.int64)
        regs = regs[(w.reg_state[regs] == 0) & ~w.reg_moving[regs] & ~w.reg_hero[regs]]
        tx = np.r_[w.b_x[works], w.reg_cx[regs]]
        ty = np.r_[w.b_y[works], w.reg_cy[regs]]
        for b in ready.tolist():
            d = np.hypot(tx - w.x[b], ty - w.y[b]) if len(tx) else np.zeros(0)
            d[(d < BOLT_MIN) | (d > STAND)] = np.inf
            d[len(works):] += STAND                    # un régiment seulement s'il n'y a aucun ouvrage à portée
            i = int(d.argmin()) if len(d) else 0
            if not len(d) or not np.isfinite(d[i]):
                self.stand[b] = False                  # plus rien à portée : elle avance
                continue
            x, y = float(tx[i]), float(ty[i])
            work = int(works[i]) if i < len(works) else -1
            self.stand[b], self.rest[b] = True, BOLT_EVERY
            self.ux[b], self.uy[b] = x - float(w.x[b]), y - float(w.y[b])
            self.bolts.append({"left": BOLT_WARN, "x": x, "y": y, "work": work})
            w.emit_fx({"t": "bolt", "u": b, "x": round(x), "y": round(y), "fx": round(float(w.x[b])),
                       "fy": round(float(w.y[b])), "r": BOLT_R, "secs": BOLT_WARN})

    def _land_bolts(self, dt: float, sold: np.ndarray) -> None:
        w = self.w
        if not self.bolts:
            return
        for a in self.bolts:
            a["left"] -= dt
        for a in [a for a in self.bolts if a["left"] <= 0]:
            hit = sold[np.hypot(w.x[sold] - a["x"], w.y[sold] - a["y"]) <= BOLT_R]
            w.aoe_dmg[hit] += damage_for(BOLT_MEN, w.wave) * w.ks[w.kind[hit], HP] * w.forge.share(hit)
            w.aoe_hit = True
            b = a["work"]
            if b >= 0 and w.b_type[b] in WORKS and math.hypot(w.b_x[b] - a["x"], w.b_y[b] - a["y"]) < 1:
                w.hit_building(b, BOLT_WORK)
        self.bolts = [a for a in self.bolts if a["left"] > 0]
