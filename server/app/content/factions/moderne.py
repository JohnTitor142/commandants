"""Armée moderne (docs/FICHES_FACTIONS.md, fiche 1) : ESCOUADES (content/squads.py) qui tirent jusqu'à la dernière
munition, vont se ravitailler, reviennent.

- Munitions = jauge « ammo » (100 = plein), dépensées SEULEMENT en tirant ; à 0, plus aucun tir.
- Ravitaillement : à l'arrêt, à moins de DEPOT_R d'un dépôt (le QG ou une caserne moderne terminée, de n'importe quel
  commandant). Un ordre fait l'aller-retour tout seul ; il part aussi de lui-même à sec (`auto`, réglable par escouade).
- CAISSES (24/12/2026) : chaque plein puise dans un stock commun aux escouades d'un commandant (`crates`) : plein
  pendant les pauses, + 1 toutes les CRATE_EVERY s en vague, livraison payée en or (`order`). Aucun choix à faire : la
  première escouade arrivée au dépôt est servie la première, même sous le feu. Rester à la base ne suffit plus.
- Sergent vivant : moins de munitions dépensées, moins de moral perdu.
- Tireurs d'élite et mortiers tirent par COUPS (UnitDef.burst) : cible choisie ici ; l'obus tombe SHELL_FLY s plus tard.
- Six compétences, une par escouade.
"""
from __future__ import annotations

import math

import numpy as np

from ... import sim
from .. import squads
from ..buildings import BARRACKS
from ..gauges import GAUGE_INDEX
from ..halls import HALLS
from ..units import (
    DPS,
    FLY,
    GOLD_BY_KIND,
    IS_BOSS,
    KIND_ABILITIES,
    KIND_GAUGE,
    KIND_INDEX,
    KIND_STATS,
    REACH,
    SHOT_PERIOD,
    UNITS,
)
from .base import FactionRules

SERGEANT, RIFLEMAN, SNIPER, MORTAR = (KIND_INDEX[k] for k in ("sergeant", "rifleman", "sniper", "mortar"))
SMG, HMG, TANK = (KIND_INDEX[k] for k in ("smg", "hmg", "tank"))
AMMO = GAUGE_INDEX["ammo"]
FULL = 100.0
SERGEANT_AMMO = 0.8            # munitions dépensées x 0,8 tant qu'un sergent vit...
SERGEANT_MORALE = 0.7          # ... et moral perdu x 0,7
DEPOT_R = 300.0                # px : on se ravitaille à moins de cette distance d'un dépôt
DEPOT_HALLS = tuple(i for i, h in enumerate(HALLS) if h.faction == "moderne")
REFILL_TIME = 8.0              # s à l'arrêt pour passer de 0 à 100
CRATES, CRATES_HALL = 20.0, 5.0      # caisses en réserve au plus : de base, et par caserne moderne à soi
CRATE_EVERY = 10.0             # s pour regagner une caisse pendant une vague
DELIVERY, DELIVERY_COST, DELIVERY_TIME = 10.0, 250.0, 15.0     # livraison : caisses (même au-delà du plafond), or, s
CRATES_LOW = 4.0               # prévenir le joueur quand il en reste moins
LEAVE_AT = 30.0                # réserve vide : une escouade repart du dépôt dès qu'elle a ces munitions-là
STAND_R = (190.0, 250.0)       # px : où une escouade s'arrête autour du dépôt (deux anneaux de places)
STAND_GAP = 95.0               # px entre deux escouades au même dépôt
TIRE = np.array([squads.SQUAD_OF[k].fire if k in squads.SQUAD_OF else math.inf for k in range(len(UNITS))])
HAS_SERGEANT = np.array([SERGEANT in squads.SQUAD_MEN.get(k, ()) for k in range(len(UNITS))])
# Caisses pour un plein complet, par type porteur
LOAD = np.ones(len(UNITS))
LOAD[[SNIPER, TANK]], LOAD[MORTAR] = 2.0, 3.0
# Étapes du ravitaillement (envoyées au client dans game.supply)
IDLE, GOING, FILLING, BACK = range(4)

AIM_EVERY = 6                  # pas entre deux choix de cible d'une escouade de tireurs d'élite ou de mortiers
SHELL_FLY = 1.5                # s de vol d'un obus
SHELL_R = 60.0                 # px touchés par un obus (les volants, non)
AIM_SPREAD = 4                 # points de chute au plus, visés en même temps par les mortiers d'une escouade
# Compétences
FRAG_DMG, FRAG_FLY = 180.0, 0.5
BARRAGE_REACH, BARRAGE_HALF, BARRAGE_BACK, BARRAGE_SLOW = 240.0, math.radians(35), 70.0, 0.5
HEADSHOT = 3.0
SHELLING_N, SHELLING_STEP = 2, 0.5     # obus par mortier vivant, s entre deux obus
PERCEE_LEN, PERCEE_SPEED, PERCEE_HP = 250.0, 110.0, 75.0   # px, px/s, PV « bruts » en dessous desquels on écrase
PERCEE_R, PERCEE_DMG, PERCEE_KNOCK = 40.0, 150.0, 90.0
FLIES = KIND_STATS[:, FLY] > 0      # (ne dépend d'aucun réglage de partie)
SMALL = np.array([u.hp <= PERCEE_HP and u.role == "monster" for u in UNITS]) & ~IS_BOSS
# IA
AI_LOW, AI_LOW_PAUSE = 35.0, 80.0      # part se ravitailler sous ce seuil (pendant une vague, pendant la pause)
AI_BUY, AI_BUY_GOLD = 6.0, 600.0       # commande une livraison sous ce stock, si elle a au moins cet or
AI_KEEP = 10.0                         # munitions gardées après une compétence


class Moderne(FactionRules):
    id = "moderne"

    def __init__(self, world):
        super().__init__(world)
        n = len(world.reg_state)
        self.auto = np.ones(n, dtype=bool)           # va se ravitailler de lui-même à 0 (joueurs ; l'IA décide seule)
        self.trip = np.zeros(n, dtype=np.int64)      # étape du ravitaillement
        self.hush = np.zeros(n, dtype=np.int64)      # à sec, mais le joueur a donné un ordre : 1 = marche en cours,
        #                                              2 = arrêté exprès (plus de départ automatique)
        self.goal = np.zeros((n, 2))                 # où la règle l'a envoyé (objectif changé = ordre du joueur)
        self.post: list[tuple] = [()] * n            # d'où il est parti : (x, y, orientation, largeur)
        self.later: list[list] = [[] for _ in range(n)]      # ordres en file, repris au retour
        self.barrage = np.zeros(n)                   # s de tir de barrage restantes
        self.percee: dict[int, dict] = {}            # chars lancés : {régiment: {x, y, t, hit}}
        self.shells: list[list] = []                 # [s avant l'impact, commandant, x, y, rayon, dégâts]
        self.volley: list[list] = []                 # pilonnage : [s avant le tir, régiment, unité, x, y, dégâts]
        self.direct: list[tuple] = []                # (commandant, unités, dégâts) au prochain pas
        self.tgt = np.full(sim.CAP, -1, dtype=np.int64)      # cible gardée des tireurs par coups
        self.led = np.zeros(n, dtype=bool)           # escouades dont un sergent est vivant
        self.crates = np.full(sim.OWNERS, CRATES)    # réserve de chaque commandant
        self.coming = np.zeros(sim.OWNERS)           # s avant l'arrivée de sa livraison (0 = aucune)
        self.warned = np.zeros(sim.OWNERS, dtype=bool)
        self.turn = np.full(n, math.inf)             # heure d'arrivée au dépôt de l'escouade qui se recharge
        self._depots, self._depots_v = np.zeros((0, 2)), -1

    def new_regiment(self, r: int) -> None:
        self.auto[r] = True
        self.trip[r] = self.hush[r] = 0
        self.barrage[r] = 0.0
        self.turn[r] = math.inf
        self.later[r] = []
        self.percee.pop(r, None)
        if KIND_GAUGE[self.w.reg_kind[r]] == AMMO:
            self.w.reg_gauge[r] = FULL

    def _mine(self) -> np.ndarray:
        """Masque des escouades en ligne."""
        w = self.w
        return (KIND_GAUGE[w.reg_kind] == AMMO) & ~w.reg_hero & (w.reg_state == sim.REG_LINE)

    # ------------------------------------------------------------------ dépôts et munitions
    def depots(self) -> np.ndarray:
        """Le QG, puis les casernes modernes terminées."""
        w = self.w
        if self._depots_v != w.b_version:
            b = np.flatnonzero((w.b_type == BARRACKS) & (w.b_prog >= 1.0) & np.isin(w.b_hall, DEPOT_HALLS))
            self._depots = np.vstack([[w.bx, w.by], np.stack([w.b_x[b], w.b_y[b]], axis=1)])
            self._depots_v = w.b_version
        return self._depots

    def _near(self) -> np.ndarray:
        """Par régiment : à portée d'un dépôt ?"""
        d = self.depots()
        return (np.hypot(self.w.reg_cx[:, None] - d[:, 0], self.w.reg_cy[:, None] - d[:, 1]) < DEPOT_R).any(axis=1)

    def update(self, dt: float) -> None:
        w = self.w
        mine = self._mine()
        self._stock(dt)
        if self.trip.any():                                      # déroute, disparition : le voyage est oublié
            gone = (self.trip > 0) & ~mine
            self.trip[gone] = IDLE
            w.reg_away[gone] = False
        if not mine.any():
            return
        fill = mine & ~w.reg_moving & (w.reg_gauge < FULL) & self._near()
        self._fill(fill, dt)
        w.f_fire[mine & (w.reg_gauge <= 0)] = 0.0
        led = np.zeros(len(mine), dtype=bool)
        led[w.reg[np.flatnonzero((w.kind == SERGEANT) & w.alive & (w.team == 0))]] = True
        self.led = led & mine
        w.f_morale[self.led] *= SERGEANT_MORALE
        self._trips(mine)
        for r in np.flatnonzero(self.barrage > 0):
            self._hold_fire(int(r), dt, bool(mine[r]))
        for r in list(self.percee):
            self._drive(r, dt, bool(mine[r]))

    # ------------------------------------------------------------------ caisses
    def cap(self, owner: int) -> float:
        w = self.w
        halls = (w.b_type == BARRACKS) & (w.b_prog >= 1.0) & (w.b_owner == owner) & np.isin(w.b_hall, DEPOT_HALLS)
        return CRATES + CRATES_HALL * int(halls.sum())

    def _uses(self, owner: int) -> bool:
        return self.w.faction[owner] == "moderne"

    def _stock(self, dt: float) -> None:
        """Réserves : pleines hors des vagues, sinon une caisse toutes les CRATE_EVERY s ; livraisons en route."""
        w = self.w
        for o in range(sim.OWNERS):
            if not self._uses(o):
                continue
            if self.coming[o] > 0:
                self.coming[o] = max(0.0, self.coming[o] - dt)
                if self.coming[o] == 0:
                    self.crates[o] += DELIVERY
                    w.notify(o, f"Livraison arrivée : + {DELIVERY:.0f} caisses de munitions.")
            cap = self.cap(o)
            if self.crates[o] < cap:
                self.crates[o] = min(cap, self.crates[o] + dt / CRATE_EVERY) if w.phase == sim.PHASE_WAVE else cap
            if self.crates[o] >= 2 * CRATES_LOW:
                self.warned[o] = False
            elif self.crates[o] < CRATES_LOW and not self.warned[o]:
                self.warned[o] = True
                w.notify(o, "Bientôt plus de caisses de munitions : commandez une livraison (en haut, à côté de l'or).")

    def _fill(self, fill: np.ndarray, dt: float) -> None:
        """Recharge les escouades à l'arrêt près d'un dépôt, dans l'ordre d'arrivée (pleine, on rend sa place)."""
        w = self.w
        self.turn[~fill] = math.inf
        regs = np.flatnonzero(fill)
        self.turn[regs] = np.minimum(self.turn[regs], w.tick)
        free = self.crates.copy()                    # ce que les premières arrivées ne se sont pas réservé
        for r in regs[np.argsort(self.turn[regs], kind="stable")]:
            o, load = int(w.reg_owner[r]), float(LOAD[w.reg_kind[r]])
            need = FULL - float(w.reg_gauge[r])
            add = min(need, FULL / REFILL_TIME * dt, max(0.0, free[o]) / load * FULL)
            free[o] -= need * load / FULL
            w.reg_gauge[r] += add
            self.crates[o] = max(0.0, self.crates[o] - add * load / FULL)

    def order(self, owner: int) -> str | None:
        """Commande une livraison de caisses. Renvoie la raison d'un refus."""
        w = self.w
        why = None
        if not self._uses(owner):
            why = "réservé à l'armée moderne"
        elif w.phase not in (sim.PHASE_PAUSE, sim.PHASE_WAVE):
            why = "la partie n'est pas en cours"
        elif self.coming[owner] > 0:
            why = "une livraison est déjà en route"
        elif not w.spend_gold(owner, DELIVERY_COST):
            why = f"il faut {DELIVERY_COST:.0f} or"
        if why:
            w.notify(owner, f"Pas de livraison : {why}.")
            return why
        self.coming[owner] = DELIVERY_TIME
        return None

    def stock(self, owner: int) -> dict | None:
        """État privé (`me.crates`) ; None pour les autres factions."""
        if not self._uses(owner):
            return None
        return {"n": round(float(self.crates[owner]), 1), "cap": int(self.cap(owner)),
                "eta": math.ceil(self.coming[owner])}

    def fire_step(self, s_target: np.ndarray, fire: np.ndarray | None, dt: float) -> None:
        w = self.w
        self._impacts(dt)
        mine = self._mine()
        if not mine.any():
            return
        u = np.flatnonzero(w.alive & (w.team == 0) & (w.reg >= 0))
        u = u[mine[w.reg[u]]]
        r, n = w.reg[u], len(w.reg_state)
        shoot = (s_target[u] >= 0) * (1.0 if fire is None else fire[u])
        lead = w.kind[u] == w.reg_kind[r]
        # Part de l'escouade qui tire, ou part de ses porteurs si elle est plus grande : des mortiers qui tirent de
        # loin, fusiliers hors de portée, se vident aussi vite que prévu
        part = np.zeros(n)
        for who in (np.ones(len(u), dtype=bool), lead):
            men = np.bincount(r[who], minlength=n)
            part = np.maximum(part, np.bincount(r[who], weights=shoot[who], minlength=n) / np.maximum(men, 1))
        k = w.reg_kind
        spend = FULL / TIRE[k] * part * np.where(HAS_SERGEANT[k] & ~self.led, 1.0 / SERGEANT_AMMO, 1.0)
        w.reg_gauge[mine] = np.maximum(0.0, w.reg_gauge - spend * dt)[mine]

    # ------------------------------------------------------------------ ravitaillement
    def supply(self, owner: int, regs: list[int], auto: bool | None) -> int:
        """Bouton « Se ravitailler » (auto None) ou case « auto » d'escouades de ce commandant."""
        w, n, full = self.w, 0, False
        mine = self._mine()
        for r in dict.fromkeys(regs):
            if not (0 <= r < len(mine) and mine[r] and w.reg_owner[r] == owner):
                continue
            if auto is not None:
                self.auto[r] = auto
            elif w.reg_gauge[r] >= FULL:
                full = True
                continue
            elif self.trip[r] in (GOING, FILLING):
                continue
            else:
                self._go(r)
            n += 1
        if full and not n:
            w.notify(owner, "Munitions déjà pleines.")
        return n

    def _go(self, r: int) -> None:
        """Envoie l'escouade au dépôt le plus proche ; son poste = son objectif du moment, avec sa file d'ordres."""
        w = self.w
        if self.trip[r] != BACK:                                 # (sur le chemin du retour : le poste reste le même)
            self.post[r] = (float(w.reg_tx[r]), float(w.reg_ty[r]), float(w.reg_tface[r]), int(w.reg_tfiles[r]))
            self.later[r] = list(w.reg_queue[r])
        w.reg_queue[r] = []
        self.hush[r] = 0
        w.reg_away[r] = True
        w.reg_cover[r] = -1
        self.barrage[r] = 0.0
        self.percee.pop(r, None)
        self.trip[r] = GOING
        x, y = self._stand(r)
        if math.hypot(x - w.reg_cx[r], y - w.reg_cy[r]) < 1.0:                # déjà sur place
            w.reg_tx[r], w.reg_ty[r] = w.reg_cx[r], w.reg_cy[r]
            w.reg_moving[r] = False
            w.reg_path[r] = []
        else:
            w._send(r, x, y, float(w.reg_face[r]), int(w.reg_files[r]))
        self.goal[r] = w.reg_tx[r], w.reg_ty[r]

    def _stand(self, r: int) -> tuple[float, float]:
        """Place libre au dépôt le plus proche : ni rocher, ni bâtiment, ni autre escouade qui s'y rend ; la plus proche
        de l'escouade. Déjà à portée d'un dépôt : elle ne bouge pas."""
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        d = self.depots()
        dist = np.hypot(d[:, 0] - cx, d[:, 1] - cy)
        if dist.min() < DEPOT_R - 5.0:
            return cx, cy
        x0, y0 = d[int(np.argmin(dist))]
        a0 = math.atan2(cy - y0, cx - x0)
        other = np.flatnonzero((w.reg_state != sim.REG_EMPTY) & ~w.reg_hero & (np.arange(len(self.trip)) != r))
        b = np.flatnonzero(w.b_type >= 0)
        best, spot = math.inf, None
        for rad in STAND_R:
            for i in range(12):
                a = a0 + (i + 1) // 2 * (1 if i % 2 else -1) * 2 * math.pi / 12
                x, y = x0 + rad * math.cos(a), y0 + rad * math.sin(a)
                if not (40 <= x < w.w - 40 and 40 <= y < w.h - 40):
                    continue
                if not w.march_cost[int(x // sim.CELL), int(y // sim.CELL)]:
                    continue
                cost = math.hypot(x - cx, y - cy)
                cost += 400.0 * int((np.hypot(w.reg_tx[other] - x, w.reg_ty[other] - y) < STAND_GAP).sum())
                cost += 400.0 * int((np.hypot(w.b_x[b] - x, w.b_y[b] - y) < 90.0).sum())
                if cost < best:
                    best, spot = cost, (x, y)
        return spot or (float(x0 + STAND_R[0] * math.cos(a0)), float(y0 + STAND_R[0] * math.sin(a0)))

    def _trips(self, mine: np.ndarray) -> None:
        """Fait avancer les allers-retours, et lance ceux des escouades de joueurs à sec."""
        w = self.w
        dry = mine & (w.reg_gauge <= 0) & (self.trip == IDLE)
        self.hush[w.reg_gauge > 0] = 0
        self.hush[(self.hush == 1) & ~w.reg_moving] = 0
        for r in np.flatnonzero(dry & self.auto & (self.hush == 0)):
            if int(w.reg_owner[r]) in w.humans:
                self._go(int(r))
        for r in np.flatnonzero(self.trip > IDLE):
            r = int(r)
            if math.hypot(w.reg_tx[r] - self.goal[r, 0], w.reg_ty[r] - self.goal[r, 1]) > 1.0:     # ordre du joueur
                self._end(r)
                self.hush[r] = 1 if w.reg_moving[r] else 2
                continue
            if self.trip[r] != BACK and w.reg_queue[r]:            # ordres ajoutés à la file : pour le retour
                self.later[r] += w.reg_queue[r]
                w.reg_queue[r] = []
            if self.trip[r] == GOING and not w.reg_moving[r]:
                self.trip[r] = FILLING
            empty = self.crates[w.reg_owner[r]] < 0.05 and w.reg_gauge[r] >= LEAVE_AT
            if self.trip[r] == FILLING and (w.reg_gauge[r] >= FULL or empty):
                self.trip[r] = BACK
                w._send(r, *self.post[r])
                w.reg_queue[r] = self.later[r]
                self.later[r] = []
                self.goal[r] = w.reg_tx[r], w.reg_ty[r]
            elif self.trip[r] == BACK and not w.reg_moving[r]:
                self._end(r)

    def _end(self, r: int) -> None:
        self.trip[r] = IDLE
        self.later[r] = []
        self.w.reg_away[r] = False

    # ------------------------------------------------------------------ tireurs par coups
    def aim_burst(self, s_target: np.ndarray, mons: np.ndarray, high: np.ndarray | None) -> None:
        """Cibles des tireurs d'élite (les monstres qui ont le plus de PV) et des mortiers (les paquets les plus
        denses), choisies par escouade tous les AIM_EVERY pas, ou dès qu'une cible est morte."""
        w = self.w
        u = np.flatnonzero(((w.kind == SNIPER) | (w.kind == MORTAR)) & w.alive & (w.team == 0) & (w.reg >= 0))
        if not len(u) or not len(mons):
            return
        mine = self._mine()
        u = u[mine[w.reg[u]] & ~w.reg_moving[w.reg[u]] & (w.reg_gauge[w.reg[u]] > 0)]
        t = self.tgt[u]
        bad = (t < 0) | ~w.alive[t] | (w.team[t] != 1)
        regs = np.unique(np.r_[w.reg[u[bad]] if w.tick % 2 else np.zeros(0, dtype=np.int64),
                               w.reg[u[(w.reg[u] + w.tick) % AIM_EVERY == 0]]]).astype(np.int64)
        for r in regs:
            men = u[w.reg[u] == r]
            self.tgt[men] = -1
            for kind, pick in ((SNIPER, self._pick_strong), (MORTAR, self._pick_crowd)):
                who = men[w.kind[men] == kind]
                if len(who):
                    self.tgt[who] = pick(int(r), who, mons, high)
        t = self.tgt[u]
        s_target[u] = np.where((t >= 0) & w.alive[t] & (w.team[t] == 1), t, -1)

    def _reach(self, r: int, kind: int, u: int, high: np.ndarray | None) -> float:
        w = self.w
        return float(w.ks[kind, REACH] * w.f_reach[r] * (sim.HIGH_REACH if high is not None and high[u] else 1.0))

    def _pick_strong(self, r: int, who: np.ndarray, mons: np.ndarray, high) -> np.ndarray:
        w = self.w
        d = np.hypot(w.x[mons] - w.reg_cx[r], w.y[mons] - w.reg_cy[r])
        near = mons[d <= self._reach(r, SNIPER, who[0], high)]
        return self._share(who, near, float(w.ks[SNIPER, DPS] * SHOT_PERIOD[SNIPER]))

    def _share(self, who: np.ndarray, near: np.ndarray, power: float) -> np.ndarray:
        """Un monstre par tireur, le plus de PV d'abord ; ce qui doit tuer un monstre n'est pas dépensé deux fois."""
        out = np.full(len(who), -1, dtype=np.int64)
        if not len(near):
            return out
        near = near[np.argsort(-self.w.hp[near], kind="stable")[:len(who)]]
        left = self.w.hp[near].copy()
        for i in range(len(who)):
            j = int(np.argmax(left))
            out[i] = near[j]
            left[j] -= power
        return out

    def _crowds(self, r: int, reach: float, least: float, mons: np.ndarray, top: int) -> np.ndarray:
        """Au plus `top` monstres au sol, au milieu des cases les plus pleines entre `least` et `reach` px."""
        w = self.w
        d = np.hypot(w.x[mons] - w.reg_cx[r], w.y[mons] - w.reg_cy[r])
        near = mons[(d <= reach) & (d >= least) & ~FLIES[w.kind[mons]]]
        if not len(near):
            return near
        cx, cy = (w.x[near] // SHELL_R).astype(np.int64), (w.y[near] // SHELL_R).astype(np.int64)
        cell, inv = np.unique(cx * 100000 + cy, return_inverse=True)
        weight = np.bincount(inv, weights=np.minimum(w.hp[near], w.ks[MORTAR, DPS] * SHOT_PERIOD[MORTAR]))
        best = np.argsort(-weight, kind="stable")[:top]
        best = best[weight[best] >= 0.5 * weight[best[0]]]             # un obus de plus au même endroit vaut mieux
        out = []
        for c in best:
            pack = near[inv == c]
            out.append(pack[np.argmin(np.hypot(w.x[pack] - w.x[pack].mean(), w.y[pack] - w.y[pack].mean()))])
        return np.array(out, dtype=np.int64)

    def _pick_crowd(self, r: int, who: np.ndarray, mons: np.ndarray, high) -> np.ndarray:
        least = float(UNITS[MORTAR].min_reach)
        spots = self._crowds(r, self._reach(r, MORTAR, who[0], high), least, mons, AIM_SPREAD)
        return spots[np.arange(len(who)) % len(spots)] if len(spots) else np.full(len(who), -1, dtype=np.int64)

    def burst(self, units: np.ndarray, targets: np.ndarray, power: np.ndarray) -> np.ndarray:
        """Les mortiers envoient un obus là où sera leur cible dans SHELL_FLY s ; les tireurs d'élite touchent."""
        w = self.w
        tube = w.kind[units] == MORTAR
        if tube.any():
            u, t = units[tube], targets[tube]
            x = np.clip(w.x[t] + w.vx[t] * SHELL_FLY, 0, w.w - 1)
            y = np.clip(w.y[t] + w.vy[t] * SHELL_FLY, 0, w.h - 1)
            self._shoot(u, x, y, power[tube])
        return np.where(tube, 0.0, power)

    def _shoot(self, u: np.ndarray, x: np.ndarray, y: np.ndarray, power: np.ndarray, radius: float = SHELL_R,
               fly: float = SHELL_FLY, what: str = "shell") -> None:
        """Obus (ou grenades) tirés par ces unités : dégâts dans `fly` s ; tout le monde les voit voler."""
        w = self.w
        owners = w.reg_owner[w.reg[u]]
        self.shells += [[fly, int(o), float(a), float(b), radius, float(p), int(w.kind[u[0]])]
                        for o, a, b, p in zip(owners, x, y, power, strict=True)]
        w.emit_fx({"t": "fx", "spell": "modern_shell", "what": what, "owner": int(owners[0]), "dur": fly,
                   "r": round(radius), "x": round(float(x[0])), "y": round(float(y[0])),
                   "pts": [[round(float(w.x[i])), round(float(w.y[i])), round(float(a)), round(float(b))]
                           for i, a, b in zip(u, x, y, strict=True)]})

    def _impacts(self, dt: float) -> None:
        """Coups directs, obus d'un pilonnage à tirer, obus qui touchent le sol."""
        w = self.w
        for owner, units, dmg in self.direct:                      # (tireurs d'élite)
            for u in units:                                       # (6 au plus ; deux tirs sur le même s'ajoutent)
                w.hit_unit(owner, int(u), dmg, SNIPER)
        self.direct = []
        if self.volley:
            for v in self.volley:
                v[0] -= dt
            for _, r, u, x, y, dmg in [v for v in self.volley if v[0] <= 0]:
                if w.alive[u] and w.reg[u] == r and w.team[u] == 0 and w.reg_state[r] == sim.REG_LINE:
                    self._shoot(np.array([u]), np.array([x]), np.array([y]), np.array([dmg]))
            self.volley = [v for v in self.volley if v[0] > 0]
        if self.shells:
            for s in self.shells:
                s[0] -= dt
            for _, owner, x, y, radius, dmg, kind in [s for s in self.shells if s[0] <= 0]:
                hit = w.monsters_near(x, y, radius)
                w.hit_units(owner, hit if radius > SHELL_R else hit[~FLIES[w.kind[hit]]], dmg, kind)
            self.shells = [s for s in self.shells if s[0] > 0]

    # ------------------------------------------------------------------ compétences
    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        w = self.w
        if w.reg_gauge[r] < a.ammo:
            return f"pas assez de munitions ({a.ammo:.0f} nécessaires)"
        out = getattr(self, "_" + a.id)(r, a, x, y)
        if not isinstance(out, str):
            w.reg_gauge[r] -= a.ammo
        return out

    def _men(self, r: int, kind: int) -> np.ndarray:
        w = self.w
        return np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r) & (w.kind == kind))

    def _force(self, r: int) -> float:
        """Part de l'escouade encore en vie x recherches d'attaque."""
        w = self.w
        return float(w.reg_alive[r] / w.reg_cap[r] * w.res_atk[w.reg_owner[r], w.reg_kind[r]])

    def _still(self, r: int, secs: float) -> bool:
        return not self.w.reg_moving[r] and self.w.reg_idle[r] >= secs

    def _frag(self, r: int, a, x: float, y: float) -> dict | str:
        w = self.w
        x, y = self._clamp(r, x, y, a.range)
        if not len(w.monsters_near(x, y, a.radius + 30.0)):
            return "aucun monstre dans la zone"
        u = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        u = u[np.argsort(np.hypot(w.x[u] - x, w.y[u] - y))[:1]]
        self._shoot(u, np.array([x]), np.array([y]), np.array([FRAG_DMG * self._force(r)]), a.radius, FRAG_FLY, "frag")
        return {}

    def _clamp(self, r: int, x: float, y: float, reach: float) -> tuple[float, float]:
        """Point visé, ramené à la portée (comme l'aperçu du client)."""
        cx, cy = float(self.w.reg_cx[r]), float(self.w.reg_cy[r])
        k = min(1.0, reach / max(1.0, math.hypot(x - cx, y - cy)))
        return cx + (x - cx) * k, cy + (y - cy) * k

    def _sweep(self, r: int, a, x, y) -> dict | str:
        return {}                                              # tout est dans l'effet temporaire (x 2, x 1,3)

    def _suppress(self, r: int, a, x, y) -> dict | str:
        if not self._still(r, 0.0):
            return "l'escouade doit être à l'arrêt"
        if not len(self._in_front(r)):
            return "aucun monstre devant l'escouade"
        self.barrage[r] = a.duration
        w = self.w
        return {"ang": round(float(w.reg_face[r]), 2), "cone": BARRAGE_REACH, "half": round(BARRAGE_HALF, 2),
                "back": BARRAGE_BACK, "secs": a.duration}

    def _in_front(self, r: int) -> np.ndarray:
        w = self.w
        c, s = math.cos(w.reg_face[r]), math.sin(w.reg_face[r])
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        hit = w.monsters_in_cone(cx - BARRAGE_BACK * c, cy - BARRAGE_BACK * s, c, s, BARRAGE_REACH + BARRAGE_BACK,
                                 BARRAGE_HALF)
        return hit[(w.x[hit] - cx) * c + (w.y[hit] - cy) * s > -10.0]

    def _hold_fire(self, r: int, dt: float, ok: bool) -> None:
        """Tir de barrage en cours : le ralenti est reposé tous les 4 pas ; un ordre de marche l'arrête."""
        self.barrage[r] = max(0.0, self.barrage[r] - dt)
        if not ok or self.w.reg_moving[r]:
            self.barrage[r] = 0.0
        elif (self.w.tick + r) % 4 == 0 and len(hit := self._in_front(r)):
            self.w.slow_units(hit, BARRAGE_SLOW, 0.4)

    def _headshot(self, r: int, a, x, y) -> dict | str:
        w = self.w
        if not self._still(r, 0.0):
            return "l'escouade doit être à l'arrêt"
        who = self._men(r, SNIPER)
        high = w._on_high(w.x, w.y) if w.has_high else None
        power = float(w.ks[SNIPER, DPS] * SHOT_PERIOD[SNIPER]) * HEADSHOT
        mons = np.flatnonzero(w.alive & (w.team == 1))
        d = np.hypot(w.x[mons] - w.reg_cx[r], w.y[mons] - w.reg_cy[r])
        t = self._share(who, mons[d <= self._reach(r, SNIPER, who[0], high)], power) if len(who) else np.zeros(0, int)
        if not (t >= 0).any():
            return "aucun monstre à portée"
        self.direct.append((int(w.reg_owner[r]), t, power * float(w.res_atk[w.reg_owner[r], SNIPER])))
        w._shots.append(np.stack([who, np.round(w.x[t]), np.round(w.y[t])], axis=1))
        return {"marks": [[round(float(w.x[i])), round(float(w.y[i]))] for i in np.unique(t)]}

    def _shelling(self, r: int, a, x: float, y: float) -> dict | str:
        w = self.w
        who = self._men(r, MORTAR)
        x, y = self._clamp(r, x, y, a.range)
        d = math.hypot(x - w.reg_cx[r], y - w.reg_cy[r])
        if not self._still(r, UNITS[MORTAR].settle):
            return f"les mortiers doivent être en place ({UNITS[MORTAR].settle:.0f} s à l'arrêt)"
        if not len(who):
            return "plus aucun mortier"
        if d < UNITS[MORTAR].min_reach:
            return "trop près (250 px au moins)"
        n = SHELLING_N * len(who)
        power = float(w.ks[MORTAR, DPS] * SHOT_PERIOD[MORTAR] * w.res_atk[w.reg_owner[r], MORTAR])
        for i in range(n):                                     # points de chute en tournesol : zone bien couverte
            rad = (a.radius - SHELL_R / 2) * math.sqrt((i + 0.5) / n)
            ang = i * 2.39996
            self.volley.append([i * SHELLING_STEP, r, int(who[i % len(who)]), x + rad * math.cos(ang),
                                y + rad * math.sin(ang), power])
        return {"zone": [round(x), round(y)], "r": a.radius, "secs": n * SHELLING_STEP + SHELL_FLY}

    def _breakthrough(self, r: int, a, x, y) -> dict | str:
        """Percée : tout droit, au pas de charge, jusqu'à PERCEE_LEN px ou au premier obstacle."""
        w = self.w
        f = float(w.reg_face[r])
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        d = w.clear_run(cx, cy, f, PERCEE_LEN, 16.0)
        if d < 60.0:
            return "un obstacle barre la route"
        w._send(r, cx + d * math.cos(f), cy + d * math.sin(f), f, int(w.reg_files[r]))
        w.reg_path[r] = []
        w.reg_queue[r] = []
        w._set_home([r])                                       # son poste est maintenant au bout de la percée
        self.percee[r] = {"x": float(w.reg_tx[r]), "y": float(w.reg_ty[r]), "t": 2.0 * d / PERCEE_SPEED,
                          "hit": np.zeros(0, dtype=np.int64)}
        return {"ang": round(f, 2), "len": round(d), "secs": round(d / PERCEE_SPEED, 2)}

    def _drive(self, r: int, dt: float, ok: bool) -> None:
        """Chars lancés : vitesse, puis tout ce que leurs chenilles touchent."""
        w, p = self.w, self.percee[r]
        p["t"] -= dt
        if not ok or p["t"] <= 0 or not w.reg_moving[r] or math.hypot(w.reg_tx[r] - p["x"], w.reg_ty[r] - p["y"]) > 1.0:
            del self.percee[r]
            return
        w.f_speed[r] *= PERCEE_SPEED / (float(w.reg_speed[r]) * sim.MARCH_SPEED)
        mons = np.flatnonzero(w.alive & (w.team == 1) & ~FLIES[w.kind])
        owner, c, s = int(w.reg_owner[r]), math.cos(w.reg_face[r]), math.sin(w.reg_face[r])
        for u in self._men(r, TANK):
            near = mons[np.hypot(w.x[mons] - w.x[u], w.y[mons] - w.y[u]) <= PERCEE_R]
            near = near[~np.isin(near, p["hit"])]
            if not len(near):
                continue
            p["hit"] = np.r_[p["hit"], near]
            small = SMALL[w.kind[near]]
            w.hit_units(owner, near, np.where(small, w.hp[near] + 1.0, PERCEE_DMG * w.res_atk[owner, TANK]), TANK)
            # repoussés vers l'avant et de côté, jamais dans le dos des chars
            w.knock_units(float(w.x[u]) - 30.0 * c, float(w.y[u]) - 30.0 * s, near[~small], PERCEE_KNOCK)

    # ------------------------------------------------------------------ IA
    def ai(self, mask: np.ndarray) -> None:
        """Relève : les escouades les plus vides d'abord, jamais plus d'un tiers de celles d'un commandant absentes."""
        w = self.w
        mine = mask & self._mine()
        if not mine.any():
            return
        low = AI_LOW_PAUSE if w.phase == sim.PHASE_PAUSE else AI_LOW
        for owner in np.unique(w.reg_owner[mine]):
            if w.phase == sim.PHASE_WAVE and self.crates[owner] < AI_BUY and self.coming[owner] == 0 \
                    and w.gold[owner] >= AI_BUY_GOLD:
                self.order(int(owner))
        want = mine & (self.trip == IDLE) & (w.reg_gauge < low)
        for owner in np.unique(w.reg_owner[want]):
            his = mine & (w.reg_owner == owner)
            room = max(1, int(his.sum()) // 3) - int((his & (self.trip > IDLE)).sum())
            regs = np.flatnonzero(want & his)
            for r in regs[np.argsort(w.reg_gauge[regs], kind="stable")][:max(0, room)]:
                self._go(int(r))

    def ai_aim(self, r: int, a) -> bool | tuple[float, float] | None:
        w = self.w
        if self.trip[r] or w.reg_gauge[r] < a.ammo + (AI_KEEP if a.ammo else 0.0):
            return False
        mons = np.flatnonzero(w.alive & (w.team == 1))
        d = np.hypot(w.x[mons] - w.reg_cx[r], w.y[mons] - w.reg_cy[r])
        if a.id in ("frag", "shelling"):
            least = UNITS[MORTAR].min_reach if a.id == "shelling" else 0.0
            spot = self._crowds(r, a.range - 1.0, least, mons, 1)
            if not len(spot) or a.id == "shelling" and not self._still(r, UNITS[MORTAR].settle):
                return False
            x, y = float(w.x[spot[0]]), float(w.y[spot[0]])
            return (x, y) if len(w.monsters_near(x, y, a.radius)) >= 8 else False
        if a.id == "sweep":
            return int((d < 130.0).sum()) >= 8
        if a.id == "suppress":
            return self._still(r, 0.0) and len(self._in_front(r)) >= 10
        if a.id == "headshot":
            strong = w.hp[mons[d < w.ks[SNIPER, REACH]]]
            return self._still(r, 0.0) and len(strong) > 0 and float(strong.max()) >= 400.0
        # Percée : elle sort de la ligne ; seulement dans un paquet de petits monstres, chars au complet et confiants
        near = self._in_front(r)
        return bool(w.reg_alive[r] == w.reg_cap[r] and w.reg_morale[r] > 60 and int(SMALL[w.kind[near]].sum()) >= 12
                    and not IS_BOSS[w.kind[near]].any() and int((~SMALL[w.kind[near]]).sum()) <= 3)

    # ------------------------------------------------------------------ client
    def state(self) -> dict:
        mine = np.flatnonzero(self._mine())
        if not len(mine):
            return {}
        w, secs = self.w, UNITS[MORTAR].settle
        # mortiers arrêtés, pas encore prêts à tirer : s restantes
        setup = {int(r): math.ceil(secs - w.reg_idle[r]) for r in mine
                 if w.reg_kind[r] == MORTAR and not w.reg_moving[r] and w.reg_idle[r] < secs}
        return {"supply": {int(r): [int(self.trip[r]), int(self.auto[r])] for r in mine},
                **({"setup": setup} if setup else {})}

    def info(self) -> dict:
        return {"squads": squads.info(), "supply": {"r": DEPOT_R, "halls": list(DEPOT_HALLS), "secs": REFILL_TIME,
                                                     "loads": {k: int(LOAD[k]) for k in squads.SQUAD_OF},
                                                     "every": CRATE_EVERY, "delivery": [int(DELIVERY),
                                                     int(DELIVERY_COST), int(DELIVERY_TIME)],
                                                     "least": float(UNITS[MORTAR].min_reach)}}


assert all(KIND_ABILITIES[k] for k in squads.SQUAD_OF)          # une compétence par escouade
assert GOLD_BY_KIND[list(squads.SQUAD_OF)].sum() == 0
