"""Roi-liche (24/12/2026, docs/FICHES_BOSS.md § 3) : un roi mort protégé par trois RELIQUAIRES, posés à l'écart de la
route de la horde. Tant qu'il en reste, il encaisse mieux (SHIELD) : il faut détacher quelqu'un pour aller les briser.

- Reliquaires : monstres immobiles et sans attaque, comme les nids (content/nests.py), dont ils partagent les règles
  communes (`Nests.camps` : gardes, mêlée au contact, postes d'attaque du clic droit). Ils apparaissent en même temps
  que lui et tombent en poussière quand il meurt ou s'en va ; leurs gardes rejoignent alors la horde.
- Lever les morts : toutes les RAISE_EVERY s, il relève les corps les plus proches, soldats compris. Le stock de
  cadavres est CELUI des morts-vivants (factions/undead.py) : un joueur qui les dépense avant lui l'en prive. Ceux
  qu'il relève tombent en poussière : ils ne laissent pas de corps.
- Fauche et Marque de mort : attaques annoncées (content/bossattacks.py).

Il n'est jamais invincible : les commandants IA ne vont pas aux reliquaires. Valeurs = premiers jets."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .nests import Nest
from .units import HP, KIND_INDEX

LICH, PHYLACTERY, RISEN = KIND_INDEX["lich"], KIND_INDEX["phylactery"], KIND_INDEX["risen"]
CELL = 32                          # même valeur que sim.py (qui importe ce module)

SHRINES = 3
SHIELD = (1.0, 0.8, 0.6, 0.4)      # dégâts reçus x, selon le nombre de reliquaires debout (0 à 3)
GUARDS = 10                        # squelettes autour de chaque reliquaire
SHRINE_BODY = 26.0                 # px : la mêlée le frappe depuis son bord
SPREAD = 1500.0                    # px : les reliquaires sont, si possible, à moins de cela les uns des autres
RAISE_EVERY, RAISE_FIRST = 12.0, 8.0     # s entre deux levées ; s après son arrivée
RAISE_N, RAISE_R = 15, 380.0       # corps relevés au plus, à moins de tant de px de lui


@dataclass
class Lich:
    unit: int
    raise_in: float = RAISE_FIRST
    shrines: list[Nest] = field(default_factory=list)
    vuln: float = 1.0              # vulnérabilité donnée par un sort (Dracula…), gardée à part du bouclier
    taken: float = 1.0             # dégâts reçus x, tels que posés au pas dernier


class Liches:
    def __init__(self, world) -> None:
        self.w = world
        self.list: list[Lich] = []
        self.rng = np.random.default_rng(world.s.seed + 6161)

    def camps(self) -> list[Nest]:
        return [s for k in self.list for s in k.shrines]

    # --- à chaque pas, avant le choix des cibles
    def step(self, dt: float) -> None:
        w = self.w
        here = np.flatnonzero(w.alive & (w.kind == LICH) & (w.team == 1)).tolist()
        for k in [k for k in self.list if k.unit not in here]:
            self._crumble(k)
        known = {k.unit for k in self.list}
        for u in here:
            if u not in known:
                self._arrive(u)
        for k in self.list:
            self._shrines(k, dt)
            self._shield(k)
            self._raise(k, dt)

    def _arrive(self, u: int) -> None:
        k = Lich(u)
        self.list.append(k)
        w = self.w
        for _ in range(SHRINES):
            at = w.nests.sites()                             # (tient compte des reliquaires déjà posés)
            if not len(at):
                break
            if k.shrines:                                    # un même détachement peut les enchaîner
                far = np.max([np.hypot(at[:, 0] - s.x, at[:, 1] - s.y) for s in k.shrines], axis=0)
                at = at[far <= max(SPREAD, float(far.min()))]
            x, y = at[int(self.rng.integers(len(at)))]
            n = w.nests.camp(PHYLACTERY, float(x), float(y), w.wave, SHRINE_BODY)
            if n is None:
                break
            k.shrines.append(n)
            w.nests.guards_for(n, GUARDS, (RISEN,))
        self._fx(k, "arrive", w.x[u], w.y[u], at=[[round(s.x), round(s.y)] for s in k.shrines])

    def _crumble(self, k: Lich) -> None:
        """Il est mort (ou entré au château) : ses reliquaires s'éteignent."""
        w = self.w
        self.list.remove(k)
        for s in k.shrines:
            if w.nests.guard[s.unit] == s.id and w.alive[s.unit]:
                w.alive[s.unit] = False
                self._fx(k, "fade", s.x, s.y)
            w.nests.release(s)

    def _shrines(self, k: Lich, dt: float) -> None:
        w = self.w
        for s in list(k.shrines):
            if not w.alive[s.unit] or w.nests.guard[s.unit] != s.id:      # brisé (sa place a pu être reprise)
                k.shrines.remove(s)
                w.nests.release(s)
                self._fx(k, "broken", s.x, s.y)
            else:
                w.nests.anger(s, dt)

    def _shield(self, k: Lich) -> None:
        w, u = self.w, k.unit
        if w.vuln_t[u] <= 0:
            k.vuln = 1.0
        elif w.u_taken[u] != k.taken:                        # un sort vient de le rendre vulnérable
            k.vuln = float(w.u_taken[u])
        k.taken = SHIELD[len(k.shrines)] * k.vuln
        w.u_taken[u] = k.taken

    def _raise(self, k: Lich, dt: float) -> None:
        w, u = self.w, k.unit
        if w.ice_t[u] > 0:
            return
        k.raise_in -= dt
        if k.raise_in > 0:
            return
        stock = w.rules["undead"]
        s = stock.near(float(w.x[u]), float(w.y[u]), RAISE_R)[:RAISE_N]
        up = []
        for c in s:
            i = w._spawn(1, RISEN, float(stock.x[c]), float(stock.y[c]))
            if i < 0:
                break
            w.m_seg[i], w.m_lane[i] = w.m_seg[u], w.m_lane[u]
            up.append(c)
        if not up:                                           # aucun corps : il attend le premier
            k.raise_in = 0.0
            return
        k.raise_in = RAISE_EVERY
        pts = stock.spend(np.array(up, dtype=np.int64))
        w.emit_fx({"t": "raise", "pts": pts})
        self._fx(k, "raise", w.x[u], w.y[u])

    # --- messages
    def _fx(self, k: Lich, stage: str, x: float, y: float, **more) -> None:
        self.w.emit_fx({"t": "lich", "stage": stage, "u": k.unit, "x": round(float(x)), "y": round(float(y)),
                        "left": len(k.shrines), "dir": self.w._dir_name(float(x), float(y)), **more})

    def state(self) -> list[dict]:
        """Une entrée par Roi-liche : part des dégâts qu'il reçoit, s avant la prochaine levée, corps à sa portée,
        reliquaires debout (mêmes champs qu'un nid)."""
        w = self.w
        full = float(w.ks[PHYLACTERY, HP])
        return [{"u": k.unit, "taken": SHIELD[len(k.shrines)], "raise": round(max(0.0, k.raise_in), 1),
                 "r": RAISE_R,
                 "bodies": min(RAISE_N, len(w.rules["undead"].near(float(w.x[k.unit]), float(w.y[k.unit]), RAISE_R))),
                 "shrines": [{"id": s.id, "u": s.unit, "x": round(s.x), "y": round(s.y),
                              "dir": w._dir_name(s.x, s.y),
                              "hp": max(1, int(np.ceil(100 * float(w.hp[s.unit]) / full))),
                              "guards": int((w.alive & (w.nests.guard == s.id)).sum()) - 1} for s in k.shrines]}
                for k in self.list]
