"""Entraide des commandants IA (24/12/2026) : une IA tranquille envoie des régiments au secteur qui plie.

Besoin d'un secteur = secondes qu'il faudrait à ses défenseurs pour abattre les monstres qui arrivent (PV des monstres à
moins de FAR px du QG / dégâts par seconde des régiments en ligne dans ce secteur). Une IA dont le besoin est faible
prête ses réserves, puis des régiments de sa ligne (LEND au plus, elle en garde toujours LEND_KEEP), au secteur qui en a
le plus besoin ; ils rentrent à leur poste quand c'est fini, ou quand leur propre secteur est menacé.

Un joueur peut aussi APPELER : un ping « à l'aide » ou « défendez » (`call`) fait venir les IA disponibles à l'endroit
montré, même si le calcul ne voyait pas de danger."""
from __future__ import annotations

import math

import numpy as np

from .. import sim
from .units import DPS, HP, REACH, SUPPORT

FAR = 2600.0              # px du QG : au-delà, un monstre ne compte pas encore (environ une minute de marche)
NEED_HIGH = 25.0          # s : un secteur au-dessus demande de l'aide...
NEED_LOW = 12.0           # ... et n'en a plus besoin en dessous
CALM = 8.0                # s : une IA en dessous peut prêter des régiments
RECALL = 18.0             # s : son propre secteur est menacé, elle les rappelle
LEND = 3                  # régiments prêtés au plus par une IA
LEND_KEEP = 3             # régiments en ligne qu'elle garde toujours chez elle
STAY = 20.0               # s qu'un renfort reste au moins sur place
FIT = 0.6                 # part de ses soldats qu'un régiment doit encore avoir pour partir
BUSY_R = 400.0            # px : un ennemi plus proche = régiment occupé
CALL_TIME = 40.0          # s que dure un appel de joueur
GAP = 125.0               # px entre deux postes de renfort
EVERY = 20                # pas entre deux décisions


class Support:
    def __init__(self, world) -> None:
        self.w = world
        n = len(world.reg_state)
        self.to = np.full(n, -1, dtype=np.int64)       # secteur aidé par chaque régiment (-1 = aucun)
        self.since = np.zeros(n)                       # s depuis son départ
        self.calls: dict[int, list] = {}               # commandant qui appelle -> [x, y, s restantes]
        self.sent = 0                                  # régiments envoyés depuis le début (mesures)
        self.need = np.zeros(sim.OWNERS)
        self.near = self.near_sector = np.zeros(0, dtype=np.int64)   # monstres comptés, et leur secteur

    # ------------------------------------------------------------------ appels des joueurs
    def call(self, owner: int, x: float, y: float) -> None:
        """Ping « à l'aide » / « défendez » : les IA disponibles viennent à cet endroit."""
        w = self.w
        if w.phase not in (sim.PHASE_PAUSE, sim.PHASE_WAVE) or len(w.humans) >= sim.OWNERS:
            return
        fresh = owner not in self.calls
        self.calls[owner] = [float(np.clip(x, 0, w.w - 1)), float(np.clip(y, 0, w.h - 1)), CALL_TIME]
        for r in np.flatnonzero(self.to == owner):               # déjà en renfort : ils suivent l'endroit montré
            if self._free(int(r)):
                self._go(int(r), owner)
        if fresh and not self._answer(owner) and not (self.to == owner).any():
            w.notify(owner, "Aucun allié ne peut venir : leurs secteurs sont attaqués.")

    # ------------------------------------------------------------------ état des secteurs
    def sector(self, x, y) -> np.ndarray:
        """Commandant dont le secteur contient chaque point."""
        w, m = self.w, self.w.map
        u = (np.arctan2(np.asarray(y) - w.by, np.asarray(x) - w.bx) - m.facing) / m.arc + 0.5
        turn = 2 * math.pi / m.arc
        u = u - np.floor((u + (turn - 1) / 2) / turn) * turn      # hors de l'arc : le secteur du bord le plus proche
        return np.clip((u * sim.OWNERS).astype(np.int64), 0, sim.OWNERS - 1)

    def _line(self) -> np.ndarray:
        w = self.w
        return (w.reg_state == sim.REG_LINE) & ~w.reg_hero & (w.reg_alive > 0)

    def measure(self) -> np.ndarray:
        """Besoin de chaque secteur, en secondes."""
        w = self.w
        u = np.flatnonzero(w._horde())
        u = u[np.hypot(w.x[u] - w.bx, w.y[u] - w.by) < FAR]
        self.near = u
        self.near_sector = self.sector(w.x[u], w.y[u])
        threat = np.bincount(self.near_sector, weights=w.hp[u], minlength=sim.OWNERS)
        r = np.flatnonzero(self._line())
        dps = np.bincount(self.sector(w.reg_cx[r], w.reg_cy[r]), weights=w.reg_alive[r] * w.ks[w.reg_kind[r], DPS],
                          minlength=sim.OWNERS)
        own = float(w.ks[0, HP])                                  # (secteur vide : jamais de division par zéro)
        self.need = threat / np.maximum(dps, own)
        return self.need

    # ------------------------------------------------------------------ décisions
    def update(self, dt: float) -> None:
        """Appelé toutes les EVERY pas ; `dt` = s écoulées depuis le dernier appel."""
        w = self.w
        ai = [o for o in range(sim.OWNERS) if o not in w.humans]
        for o in list(self.calls):
            self.calls[o][2] -= dt
            if self.calls[o][2] <= 0:
                del self.calls[o]
        self.since += dt
        need = self.measure()
        for r in np.flatnonzero(self.to >= 0):
            o, t = int(w.reg_owner[r]), int(self.to[r])
            if w.reg_state[r] != sim.REG_LINE or o in w.humans:
                self.to[r] = -1
            elif t not in self.calls and self.since[r] > STAY and (need[t] < NEED_LOW or need[o] > RECALL):
                self.to[r] = -1                                   # l'IA le renvoie à son poste (_update_ai)
        for t in list(self.calls):
            self._answer(t)
        for t in np.argsort(-need):
            if need[t] < NEED_HIGH:
                break
            for o in sorted(ai, key=lambda k: need[k]):
                if o != t and need[o] < CALM:
                    self._send(o, int(t))

    def _answer(self, t: int) -> bool:
        """Les IA pas trop menacées répondent à l'appel du commandant t."""
        w = self.w
        if not self.need.any():
            self.measure()
        return any([self._send(o, t) for o in range(sim.OWNERS)
                    if o != t and o not in w.humans and self.need[o] < RECALL])

    def _free(self, r: int) -> bool:
        """Ce régiment peut-il partir ? Ni entamé, ni au contact, ni mené par sa règle de faction."""
        w = self.w
        if (w.reg_state[r] != sim.REG_LINE or w.reg_away[r] or w.ai_lead[r] or w.reg_cover[r] >= 0 or w.reg_waver[r] > 0
                or w.reg_alive[r] < FIT * w.reg_cap[r] or SUPPORT[w.reg_kind[r]]):
            return False
        u = self.near
        return not len(u) or np.hypot(w.x[u] - w.reg_cx[r], w.y[u] - w.reg_cy[r]).min() > BUSY_R

    def _send(self, o: int, t: int) -> int:
        """L'IA o prête ce qu'elle peut au secteur t : ses réserves d'abord."""
        w = self.w
        mine = np.flatnonzero(self._line() & (w.reg_owner == o))
        out = int((self.to[mine] >= 0).sum())
        home = mine[(self.to[mine] < 0) & (w.reg_reserve[mine] != sim.POST_HIGH)]
        n = min(LEND - out, len(home) - LEND_KEEP)
        go = []
        for r in home[np.argsort(-w.reg_reserve[home], kind="stable")]:
            if len(go) < n and not w.reg_moving[r] and self._free(int(r)):
                go.append(int(r))
        for r in go:
            self._go(r, t)
            self.since[r] = 0.0
        self.sent += len(go)
        if go and t in w.humans:
            many = len(go) > 1
            w.notify(t, f"{sim.OWNER_NAMES[o]} vous envoie {len(go)} régiment{'s' * many} en renfort.")
        return len(go)

    def _go(self, r: int, t: int) -> None:
        self.to[r] = t
        x, y, face = self._spot(r, t)
        self.w._send(r, x, y, face, int(self.w.reg_files[r]))

    def _spot(self, r: int, t: int) -> tuple[float, float, float]:
        """Place libre dans la ligne du secteur t, du côté d'où arrivent les monstres ; les tireurs derrière. Appel d'un
        joueur : autour du point montré."""
        w = self.w
        u = self.near[self.near_sector == t]
        ang = w.map.angle((t + 0.5) / sim.OWNERS)
        if len(u):                                                # milieu du quart de la horde le plus avancé
            u = u[np.argsort(np.hypot(w.x[u] - w.bx, w.y[u] - w.by))[:max(1, len(u) // 4)]]
            ang = math.atan2(float(w.y[u].mean()) - w.by, float(w.x[u].mean()) - w.bx)
        lines = np.flatnonzero(self._line())
        there = lines[(self.sector(w.reg_cx[lines], w.reg_cy[lines]) == t) & (self.to[lines] < 0)]
        melee = w.ks[w.reg_kind[r], REACH] < 60
        if t in self.calls:
            cx, cy = self.calls[t][:2]
            if math.hypot(cx - w.bx, cy - w.by) > 1.0:
                ang = math.atan2(cy - w.by, cx - w.bx)
        else:
            rad = np.hypot(w.reg_cx[there] - w.bx, w.reg_cy[there] - w.by)
            rad = float(np.clip(np.median(rad), 550.0, 1500.0)) if len(there) else 800.0
            cx, cy = w.bx + rad * math.cos(ang), w.by + rad * math.sin(ang)
        if not melee:
            cx, cy = cx - 130.0 * math.cos(ang), cy - 130.0 * math.sin(ang)
        busy = np.flatnonzero((w.reg_state != sim.REG_EMPTY) & ~w.reg_hero & (np.arange(len(w.reg_state)) != r))
        best, spot = math.inf, None
        for back in range(5):                                     # rangs de plus en plus en arrière
            for side in (0, 1, -1, 2, -2, 3, -3, 4, -4):
                x = cx - back * GAP * math.cos(ang) - side * GAP * math.sin(ang)
                y = cy - back * GAP * math.sin(ang) + side * GAP * math.cos(ang)
                if not (60 <= x < w.w - 60 and 60 <= y < w.h - 60):
                    continue
                if not w.march_cost[int(x // sim.CELL), int(y // sim.CELL)]:
                    continue
                cost = GAP * (abs(side) + 1.5 * back)
                if len(busy):
                    cost += 1e4 * (np.hypot(w.reg_tx[busy] - x, w.reg_ty[busy] - y) < 0.8 * GAP).sum()
                if cost < best:
                    best, spot = cost, (x, y)
        x, y = spot or (float(w.reg_cx[r]), float(w.reg_cy[r]))
        return x, y, ang
