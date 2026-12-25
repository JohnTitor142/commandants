"""Monstres à particularité (25/12/2026, docs/FICHES_BESTIAIRE.md étape 1). Chacun pose une question au joueur :

- PORTE-PAVOIS : de face, les tirs directs et les tours lui font COVER fois leurs dégâts, et il ABRITE les monstres qui
  le suivent (SHELTER). Ceux-là règlent leur pas sur le sien. Réponse : la mêlée, les flancs, la magie de zone.
- SANGLIER DE GUERRE : il gratte le sol (SCRATCH s), puis charge tout droit à travers les rangs. Des lanciers de face
  l'embrochent ; une troupe lourde, un carré ou une tortue l'arrêtent ; un mur ou un rocher l'assomme.
- TROLL DES MARAIS : il se régénère dès qu'on le laisse tranquille CALM s ; le feu l'en empêche.

Ils REMPLACENT des rats et des gobelins de même valeur en or (`counts`, `sim.wave_plan`) : la vague est plus dure, pas
plus nombreuse. État par unité, remis à zéro quand le numéro ressert (`reset`). Valeurs = premiers jets."""
from __future__ import annotations

import math

import numpy as np

from . import endless as el
from .daytime import night_wave
from .formations import SQUARE, TESTUDO
from .units import FLY, HERO_KIND, IS_BOSS, KIND_INDEX, SPEED, UNITS

PAVISE, BOAR, SWAMP = (KIND_INDEX[k] for k in ("pavise", "boar", "swamp"))
FIRST = {PAVISE: (4, 6.0, 2.1), BOAR: (5, 6.0, 2.2), SWAMP: (9, 2.0, 1.2),   # vague, nombre, en plus par vague
         KIND_INDEX["gobsapper"]: (6, 4.0, 1.5), KIND_INDEX["prowler"]: (7, 5.0, 1.9),        # (content/raiders.py)
         KIND_INDEX["orcballista"]: (13, 1.0, 0.6),
         KIND_INDEX["spectre"]: (8, 5.0, 1.6), KIND_INDEX["darkknight"]: (12, 1.0, 0.34)}    # (content/dark.py)
NIGHTLY = (KIND_INDEX["spectre"],)                     # seulement dans les vagues de nuit
PACK = {KIND_INDEX["darkknight"]: 12}                  # comptés par blocs de 12
VALUE = {k: UNITS[k].gold for k in FIRST}

COVER, FRONT = 1 / 3, math.cos(math.radians(60))       # Pavois : dégâts reçus des tirs venus de face (± 60°)
SHELTER, SHELTER_R = 0.5, 70.0                         # … par ceux qui le suivent à moins de 70 px
SHELTER_EVERY = 5                                      # pas entre deux recherches de qui suit qui
LONERS = tuple(KIND_INDEX[k] for k in ("boar", "warg", "pavise"))     # n'attendent personne

IDLE, SCRATCHING, RUSHING, STUNNED = range(4)
SIGHT, NEAR = 200.0, 50.0                              # Sanglier : distance d'où il se lance
SCRATCH, RUN, STUN, REST = 1.0, 380.0, 3.0, 8.0        # s, px, s, s
RUSH_SPEED = 145.0                                     # px/s (la limite du protocole est à 159)
RUSH_R, RUSH_HIT, RUSH_MEN = 24.0, 14.0, 16            # portée du choc, dégâts (x réglage), hommes bousculés au plus
RUSH_PUSH = 34.0                                       # px : écart d'un soldat bousculé
IMPALE = 0.35                                          # part de ses PV perdue sur les lances
PIKES = np.array([u.id in ("spear", "bonespear") for u in UNITS])
HEAVY = np.array([u.role == "tank" for u in UNITS])

REGROW, CALM, SCORCH = 0.04, 2.0, 6.0                  # Troll : part des PV max par s ; s sans coup ; s sans repousse


def counts(n: int, size: float = 1.0) -> dict[int, int]:
    """Combien de chaque dans la vague n."""
    return {k: int(round((base + more * (min(n, el.TOP) - first)) * size)) * PACK.get(k, 1)
            for k, (first, base, more) in FIRST.items() if n >= first and (k not in NIGHTLY or night_wave(n))}


class Mobs:
    def __init__(self, world) -> None:
        n = len(world.alive)
        self.w = world
        self.behind = np.full(n, -1, dtype=np.int64)   # porte-pavois qui abrite cette unité
        self.state = np.zeros(n, dtype=np.int8)        # sanglier
        self.t = np.zeros(n)                           # … s restantes dans cet état
        self.rest = np.zeros(n)                        # … s avant la prochaine charge
        self.ux, self.uy = np.zeros(n), np.zeros(n)    # … direction de la charge
        self.calm = np.zeros(n)                        # troll : s depuis le dernier coup reçu
        self.scorch = np.zeros(n)                      # … s encore sans repousse
        self.hits: dict[int, set[int]] = {}            # soldats déjà bousculés par cette charge
        self.pavises = np.zeros(0, dtype=np.int64)

    def reset(self, units) -> None:
        self.behind[units] = -1
        self.state[units] = IDLE
        self.t[units] = self.rest[units] = self.calm[units] = self.scorch[units] = 0.0

    def _live(self, kind: int) -> np.ndarray:
        w = self.w
        return np.flatnonzero((w.kind == kind) & w.alive & (w.team == 1))

    # --- à chaque pas, avant le choix des cibles
    def step(self, dt: float, sold: np.ndarray) -> None:
        if self.w.tick % SHELTER_EVERY == 0:
            self._follow()
        boars = self._live(BOAR)
        if len(boars):
            self._charge(boars, sold, dt)
        trolls = self._live(SWAMP)
        if len(trolls):
            self._regrow(trolls, dt)

    # --- porte-pavois
    def _follow(self) -> None:
        """Qui marche à l'abri de qui : les monstres au sol juste derrière un pavois."""
        w = self.w
        self.pavises = p = self._live(PAVISE)
        self.behind[:] = -1
        if not len(p):
            return
        m = np.flatnonzero(w.alive & (w.team == 1) & (w.ks[w.kind, FLY] <= 0) & ~IS_BOSS[w.kind] & (w.kind != PAVISE))
        dx, dy = w.x[m][:, None] - w.x[p], w.y[m][:, None] - w.y[p]
        d = np.hypot(dx, dy)
        back = dx * np.cos(w.face[p]) + dy * np.sin(w.face[p]) < -0.3 * d
        d = np.where(back & (d <= SHELTER_R), d, np.inf)
        best = d.argmin(axis=1)
        ok = np.isfinite(d[np.arange(len(m)), best])
        self.behind[m[ok]] = p[best[ok]]

    def _faces(self, p: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
        """Ces porte-pavois regardent-ils vers ces points ?"""
        w = self.w
        dx, dy = sx - w.x[p], sy - w.y[p]
        return dx * np.cos(w.face[p]) + dy * np.sin(w.face[p]) >= FRONT * np.hypot(dx, dy)

    def cover(self, targets: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
        """x dégâts d'un tir direct (ou d'une tour) parti de (sx, sy) sur ces cibles."""
        w, out = self.w, np.ones(len(targets))
        k = np.flatnonzero((w.kind[targets] == PAVISE) & (w.team[targets] == 1))
        out[k[self._faces(targets[k], sx[k], sy[k])]] = COVER
        k = np.flatnonzero(self.behind[targets] >= 0)
        p = self.behind[targets[k]]
        held = w.alive[p] & (w.kind[p] == PAVISE)
        out[k[held & self._faces(p, sx[k], sy[k])]] = SHELTER
        return out

    def pace(self, mons: np.ndarray, spd: np.ndarray) -> np.ndarray:
        """Ceux qu'il abrite restent derrière lui au lieu de le dépasser."""
        w = self.w
        if not len(self.pavises):
            return spd
        k = np.flatnonzero((self.behind[mons] >= 0) & ~np.isin(w.kind[mons], LONERS) & (w.champions.trait[mons] < 0))
        p = self.behind[mons[k]]
        k = k[w.alive[p]]
        spd[k] = np.minimum(spd[k], w.ks[PAVISE, SPEED])
        return spd

    # --- sanglier
    def busy(self, mons: np.ndarray) -> np.ndarray:
        """Il gratte, charge ou est assommé : il ne mord personne."""
        return self.state[mons] != IDLE

    def rushing(self, units: np.ndarray) -> np.ndarray:
        return self.state[units] == RUSHING

    def held(self, units: np.ndarray) -> np.ndarray:
        return (self.state[units] == SCRATCHING) | (self.state[units] == STUNNED)

    def _set(self, u: int, state: int, secs: float, stage: str) -> None:
        w = self.w
        self.state[u], self.t[u] = state, secs
        if state == STUNNED:
            self.rest[u] = REST
        w.emit_fx({"t": "boar", "stage": stage, "u": u, "x": round(float(w.x[u])), "y": round(float(w.y[u])),
                   "a": round(math.atan2(self.uy[u], self.ux[u]), 2), "secs": round(secs, 1)})

    def _end(self, u: int) -> None:
        self.state[u], self.rest[u] = IDLE, REST
        self.hits.pop(u, None)

    def _charge(self, boars: np.ndarray, sold: np.ndarray, dt: float) -> None:
        w = self.w
        self.t[boars] -= dt
        self.rest[boars] = np.maximum(0.0, self.rest[boars] - dt)
        # gelé, ou projeté par un sort : sa charge est brisée
        broken = boars[(self.state[boars] != IDLE) & ((w.ice_t[boars] > 0) | (w.kb_t[boars] > 2.5 * dt))]
        for u in broken.tolist():
            self._end(u)
        men = sold[~w.u_air[sold]]
        ready = boars[(self.state[boars] == IDLE) & (self.rest[boars] <= 0) & (w.ice_t[boars] <= 0)]
        if len(ready) and len(men):
            line = men[w.reg_state[w.reg[men]] == 0]
            to, d = self._nearest(ready, line)
            for u, v in zip(ready[(d <= SIGHT) & (d >= NEAR)].tolist(), to[(d <= SIGHT) & (d >= NEAR)].tolist(),
                            strict=True):
                self._aim(u, v)
                self._set(u, SCRATCHING, SCRATCH, "scratch")
        for u in boars[(self.state[boars] != IDLE) & (self.t[boars] <= 0)].tolist():
            if self.state[u] == SCRATCHING:
                near = men[np.hypot(w.x[men] - w.x[u], w.y[men] - w.y[u]) <= SIGHT * 1.3]
                if len(near):                            # il vise au dernier moment
                    self._aim(u, int(near[np.hypot(w.x[near] - w.x[u], w.y[near] - w.y[u]).argmin()]))
                self.hits[u] = set()
                self._set(u, RUSHING, RUN / RUSH_SPEED, "rush")
            else:
                self._end(u)
        for u in boars[self.state[boars] == RUSHING].tolist():
            self._run(u, men, dt)

    def _nearest(self, units: np.ndarray, men: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if not len(men):
            return np.zeros(len(units), dtype=np.int64), np.full(len(units), np.inf)
        w = self.w
        d = np.hypot(w.x[units][:, None] - w.x[men], w.y[units][:, None] - w.y[men])
        i = d.argmin(axis=1)
        return men[i], d[np.arange(len(units)), i]

    def _aim(self, u: int, v: int) -> None:
        w = self.w
        dx, dy = float(w.x[v] - w.x[u]), float(w.y[v] - w.y[u])
        d = math.hypot(dx, dy) + 1e-6
        self.ux[u], self.uy[u] = dx / d, dy / d

    def _run(self, u: int, men: np.ndarray, dt: float) -> None:
        """Un pas de charge : obstacle, lances, ou hommes bousculés."""
        w = self.w
        x, y, ux, uy = float(w.x[u]), float(w.y[u]), float(self.ux[u]), float(self.uy[u])
        if w.solid_at(x + ux * 14, y + uy * 14):
            self._set(u, STUNNED, STUN, "wall")
            return
        dx, dy = w.x[men] - x, w.y[men] - y
        hit = np.flatnonzero((np.hypot(dx, dy) <= RUSH_R) & (dx * ux + dy * uy > -4) & ~w.on_wall(men))
        seen = self.hits.setdefault(u, set())
        hit = hit[[int(v) not in seen for v in men[hit]]] if len(hit) else hit
        if len(hit):
            v, r = men[hit], w.reg[men[hit]]
            form = w.reg_form[r]
            facing = np.cos(w.face[v]) * dx[hit] + np.sin(w.face[v]) * dy[hit] < -0.5 * np.hypot(dx[hit], dy[hit])
            sharp = facing & PIKES[w.kind[v]]
            firm = (facing & (HEAVY[w.kind[v]] | (form == TESTUDO))) | (form == SQUARE)
            if sharp.any():                              # il s'embroche
                p = int(v[np.flatnonzero(sharp)[0]])
                w.hit_units(int(w.reg_owner[w.reg[p]]), np.array([u]), IMPALE * w.unit_max_hp(u), int(w.kind[p]),
                            raw=True)
                self._set(u, STUNNED, STUN, "spears")
                return
            if firm.any():
                self._set(u, STUNNED, STUN, "stopped")
                return
            seen.update(v.tolist())
            w.aoe_dmg[v] += RUSH_HIT * w.mob_dps
            w.aoe_hit = True
            side = np.sign(dx[hit] * -uy + dy[hit] * ux)
            side[side == 0] = 1.0
            live = v[w.kind[v] != HERO_KIND]             # (projetés de côté : il s'ouvre un couloir)
            s = side[w.kind[v] != HERO_KIND]
            w.knock_units(w.x[live] - (ux * 0.5 - uy * s), w.y[live] - (uy * 0.5 + ux * s), live, RUSH_PUSH)
            if len(seen) >= RUSH_MEN:
                self._end(u)
                return
        w.kb_vx[u], w.kb_vy[u], w.kb_t[u] = ux * RUSH_SPEED, uy * RUSH_SPEED, dt * 1.5

    # --- troll des marais
    def hurt(self, loss: np.ndarray) -> None:
        self.calm[loss > 0] = 0.0

    def _regrow(self, trolls: np.ndarray, dt: float) -> None:
        w = self.w
        self.calm[trolls] += dt
        self.scorch[trolls] = np.where(w.burn_t[trolls] > 0, SCORCH, np.maximum(0.0, self.scorch[trolls] - dt))
        t = self.growing(trolls)
        top = w.champions.max_hp(t)
        w.hp[t] = np.minimum(top, w.hp[t] + REGROW * top * dt)

    def growing(self, trolls: np.ndarray) -> np.ndarray:
        w = self.w
        return trolls[(self.calm[trolls] >= CALM) & (self.scorch[trolls] <= 0)
                      & (w.hp[trolls] < w.champions.max_hp(trolls) - 0.5)]

    def state_for_client(self) -> dict:
        """Trolls qui se régénèrent, sangliers assommés [unité, s]."""
        b = self._live(BOAR)
        b = b[self.state[b] == STUNNED]
        return {"grow": self.growing(self._live(SWAMP)).tolist(),
                "stun": [[int(u), round(float(self.t[u]), 1)] for u in b]}
