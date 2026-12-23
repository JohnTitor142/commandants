"""Empire du Soleil : PROPAGANDE ET RÉPRESSION (docs/FICHES_FACTIONS.md § 2).

Les Crieurs (Discours) et les Commissaires (Répression) poussent les régiments ; chaque usage monte leur TENSION
(jauge « tension », 0 à 100) et tire un RISQUE DE RÉVOLTE (`risk`), affiché avant le clic. Une révolte s'annonce
REVOLT_DELAY s ; une Répression pendant ce temps l'écrase, sinon les soldats passent à l'ennemi : unités de l'équipe 1
(la horde) au type et aux statistiques de SOLDAT, sans régiment ; ils ne rapportent rien et coûtent 1 PV au QG
(`UnitDef.base_dmg`).
Les types sans jauge de tension (Prétoriens, Crieurs, Commissaires) sont loyaux.
"""
from __future__ import annotations

import math

import numpy as np

from ... import sim
from ..gauges import GAUGE_INDEX
from ..units import BONUS, KIND_GAUGE
from .base import FactionRules

TENSE = np.equal(KIND_GAUGE, GAUGE_INDEX["tension"])     # types qui ont une tension
TENSION_MAX = 100.0
SPEECH_TENSION, REPRESS_TENSION = 20.0, 30.0
CALM_AFTER, CALM_RATE = 5.0, 2.0        # s hors combat avant que la tension retombe, et de combien par seconde
RISK_AT, RISK = (40.0, 60.0, 80.0, 100.0), (0.0, 0.12, 0.23, 0.35)     # risque selon la tension atteinte

SPEECH_R, SPEECH_TIME = 250.0, 8.0
SPEECH_ATK, SPEECH_SPEED, SPEECH_MORALE = 1.4, 1.15, 15.0
REPRESS_PICK = 90.0                     # px : distance maximale entre le point visé et le régiment
REPRESS_LOSS, CRUSH_LOSS = 0.10, 0.20   # part des hommes perdus ; idem pour écraser une révolte annoncée
STEADY_TIME = 10.0                      # s sans déroute possible après une Répression
REVOLT_DELAY = 3.0                      # s d'annonce
AURA_R, AURA_MORALE = 200.0, 0.8        # près de Commissaires : moral perdu x 0,8 (pas de cumul)

AI_TENSION = 40.0                       # l'IA ne fait pas de Discours s'il pousse un régiment au-delà
AI_MORALE = 25.0                        # l'IA réprime un régiment dont le moral passe sous cette valeur


def risk(tension: float) -> float:
    """Probabilité de révolte (0 à 0,35) quand un Discours ou une Répression amène un régiment à cette tension."""
    return float(np.interp(tension, RISK_AT, RISK))


class Empire(FactionRules):
    id = "empire"

    def __init__(self, world):
        super().__init__(world)
        n = len(world.reg_state)
        self.quiet = np.zeros(n)                 # s passées hors combat
        self.revolt = np.zeros(n)                # s avant qu'un régiment ne passe à l'ennemi (0 = pas de révolte)
        self.rng = np.random.default_rng(world.s.seed + 15485863)     # tirages à part : le reste ne change pas

    def new_regiment(self, r: int) -> None:
        self.quiet[r] = self.revolt[r] = 0.0

    # ------------------------------------------------------------------ à chaque pas
    def update(self, dt: float) -> None:
        w = self.w
        steady = w.reg_steady > 0
        if steady.any():                                  # sous la Répression : le moral ne tombe pas à zéro
            w.reg_steady[steady] = np.maximum(w.reg_steady[steady] - dt, 0.0)
            w.reg_morale[steady] = np.maximum(w.reg_morale[steady], 1.0)
        live = (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero
        mine = live & TENSE[w.reg_kind]
        if mine.any():
            fight = np.bincount(w.reg[w.alive & (w.team == 0) & (w.anim == sim.ANIM_ATTACK)],
                                minlength=len(mine)) > 0
            self.quiet = np.where(fight, 0.0, self.quiet + dt)
            calm = mine & (self.quiet >= CALM_AFTER) & (w.reg_gauge > 0)
            w.reg_gauge[calm] = np.maximum(w.reg_gauge[calm] - CALM_RATE * dt, 0.0)
        watched = set()                                   # près d'un commissaire (deux ne se cumulent pas)
        for c in np.flatnonzero(live & (w.reg_kind == sim.COMMISSAR) & ~w.reg_mixed):
            watched.update(self._near(int(c), AURA_R))
        if watched:
            w.f_morale[list(watched)] *= AURA_MORALE
        for r in np.flatnonzero(self.revolt > 0):
            self.revolt[r] -= dt
            if w.reg_state[r] == sim.REG_EMPTY or w.reg_alive[r] == 0:      # anéanti avant d'avoir trahi
                self.revolt[r] = 0.0
            elif self.revolt[r] <= 0:
                self._betray(int(r))
                self.revolt[r] = 0.0

    def _near(self, c: int, radius: float) -> list[int]:
        """Autres régiments en ligne du même commandant (héros exclu) à moins de `radius` du régiment `c`."""
        w = self.w
        ok = ((w.reg_state == sim.REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero & (w.reg_owner == w.reg_owner[c])
              & (np.hypot(w.reg_cx - w.reg_cx[c], w.reg_cy - w.reg_cy[c]) < radius))
        ok[c] = False
        return np.flatnonzero(ok).tolist()

    # ------------------------------------------------------------------ tension et révolte
    def _press(self, r: int, amount: float) -> None:
        """Un régiment subit un Discours ou une Répression : la tension monte, puis on tire le risque atteint."""
        w = self.w
        if not TENSE[w.reg_kind[r]] or self.revolt[r] > 0:
            return
        w.reg_gauge[r] = min(TENSION_MAX, w.reg_gauge[r] + amount)
        if self.rng.random() < risk(float(w.reg_gauge[r])):
            self.revolt[r] = REVOLT_DELAY
            self._tell(r, "warn")

    def _tell(self, r: int, stage: str) -> None:
        """Annonce à tous : "warn" (révolte dans 3 s), "crushed" (écrasée), "done" (passé à l'ennemi)."""
        w = self.w
        w.emit_fx({"t": "revolt", "stage": stage, "reg": r, "owner": int(w.reg_owner[r]), "kind": int(w.reg_kind[r]),
                   "x": round(float(w.reg_cx[r])), "y": round(float(w.reg_cy[r]))})

    def _betray(self, r: int) -> None:
        """Le régiment passe à l'ennemi : ses soldats deviennent des monstres là où ils sont, sa place est libérée."""
        w = self.w
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        self._tell(r, "done")
        w.team[men] = 1
        w.reg[men] = -1
        w.w_owner[men] = w.reg_owner[r]                   # seulement pour la couleur affichée
        w.u_atk[men] = w.u_taken[men] = w.u_speed[men] = 1.0
        w.m_seg[men], w.m_angry[men] = -1, 0.0            # pas de chemin : droit vers le QG, ou sur qui est proche
        w.turned[men] = True
        w._free_regiment(r)

    def _kill_men(self, r: int, share: float) -> int:
        """Exécute cette part des hommes (un au moins, jamais le dernier), au hasard, sans perte de moral."""
        w = self.w
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        n = min(max(1, round(share * len(men))), len(men) - 1)
        if n > 0:
            w.alive[self.rng.choice(men, size=n, replace=False)] = False
            w.reg_alive[r] = len(men) - n
        return max(n, 0)

    # ------------------------------------------------------------------ compétences
    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        return getattr(self, "_" + a.id)(r, a, x, y)

    def _discourse(self, r: int, a, x, y) -> dict | str:
        w = self.w
        crowd = self._near(r, SPEECH_R)
        if not crowd:
            return "aucun de vos régiments à portée"
        for t in crowd:
            w.aid_reg(t, "discourse", SPEECH_TIME, atk=SPEECH_ATK, speed=SPEECH_SPEED)
            w.reg_morale[t] = min(w.reg_max_morale[t], w.reg_morale[t] + SPEECH_MORALE)
            self._press(t, SPEECH_TENSION)
        return {"r": SPEECH_R}

    def _repression(self, r: int, a, x: float, y: float) -> dict | str:
        """Vise le régiment du commandant le plus proche du point cliqué."""
        w = self.w
        near = self._near(r, a.range)
        d = [math.hypot(w.reg_cx[t] - x, w.reg_cy[t] - y) for t in near]
        if not near or min(d) > REPRESS_PICK:
            return "visez un de vos régiments, à portée des commissaires"
        t = near[int(np.argmin(d))]
        if w.reg_alive[t] < 2:
            return "plus assez d'hommes"
        crush = self.revolt[t] > 0
        self._kill_men(t, CRUSH_LOSS if crush else REPRESS_LOSS)
        w.reg_morale[t] = w.reg_max_morale[t]
        w.reg_steady[t] = STEADY_TIME
        if crush:                                         # pas de nouveau tirage : elle est écrasée
            self.revolt[t] = 0.0
            w.reg_gauge[t] = min(TENSION_MAX, w.reg_gauge[t] + REPRESS_TENSION)
            self._tell(t, "crushed")
        else:
            self._press(t, REPRESS_TENSION)
        return {"to": t}

    def _force(self, r: int) -> float:
        """Un régiment entamé frappe moins fort ; ses recherches comptent."""
        w = self.w
        return float(w.reg_alive[r]) / float(w.reg_cap[r]) * float(w.res_atk[w.reg_owner[r], w.reg_kind[r]]
                                                                   * w.f_atk[r])

    def _throw(self, r: int, units: np.ndarray, a, targets: np.ndarray) -> None:
        """Dégâts de `a` à ces monstres, et un projectile visible par soldat vers les points `targets` (n, 2)."""
        w = self.w
        w.hit_units(int(w.reg_owner[r]), units, a.damage * self._force(r) * BONUS[w.reg_kind[r], w.kind[units]])
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        t = targets[np.arange(len(men)) % len(targets)]
        w._shots.append(np.column_stack([men, np.round(t)]))
        w.shot_t[men] = 0.0

    def _pila(self, r: int, a, x, y) -> dict | str:
        w = self.w
        ax, ay, bx, by = w._front_line(r)
        c, s = math.cos(w.reg_face[r]), math.sin(w.reg_face[r])
        hit = w.monsters_along(ax, ay, bx, by, a.zone)
        hit = hit[(w.x[hit] - w.reg_cx[r]) * c + (w.y[hit] - w.reg_cy[r]) * s > -sim.SPACING]     # devant
        if not len(hit):
            return "aucun monstre à portée"
        self._throw(r, hit, a, np.column_stack([w.x[hit], w.y[hit]]))
        return {"line": [round(ax), round(ay), round(bx), round(by)], "zone": a.zone, "ahead": True,
                "ang": round(float(w.reg_face[r]), 2)}

    def _piercing(self, r: int, a, x: float, y: float) -> dict | str:
        """Un trait tout droit, du régiment vers le point visé, sur toute la portée."""
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        ang = math.atan2(y - cy, x - cx) if math.hypot(x - cx, y - cy) > 1.0 else float(w.reg_face[r])
        ex, ey = cx + a.range * math.cos(ang), cy + a.range * math.sin(ang)
        hit = w.monsters_along(cx, cy, ex, ey, a.line)
        if not len(hit):
            return "aucun monstre sur la ligne"
        self._throw(r, hit, a, np.array([[ex, ey]]))
        return {"line": [round(cx), round(cy), round(ex), round(ey)], "zone": a.line, "ang": round(ang, 2)}

    # ------------------------------------------------------------------ IA
    def ai_aim(self, r: int, a) -> bool | tuple[float, float] | None:
        w = self.w
        if a.id == "discourse":                           # au combat, et sans jamais dépasser le seuil sans risque
            crowd = self._near(r, SPEECH_R)
            tense = [t for t in crowd if TENSE[w.reg_kind[t]]]
            return (any(self.quiet[t] == 0 for t in tense)
                    and all(w.reg_gauge[t] + SPEECH_TENSION <= AI_TENSION for t in tense))
        if a.id == "repression":                          # une révolte annoncée d'abord, puis le moral le plus bas
            sad = [t for t in self._near(r, a.range) if self.revolt[t] > 0 or w.reg_morale[t] < AI_MORALE]
            if not sad:
                return False
            t = min(sad, key=lambda t: (self.revolt[t] <= 0, w.reg_morale[t]))
            return float(w.reg_cx[t]), float(w.reg_cy[t])
        if a.id == "piercing":                            # vers le plus robuste
            m = w.strongest_monster(float(w.reg_cx[r]), float(w.reg_cy[r]), a.range)
            return False if m is None else (float(w.x[m]), float(w.y[m]))
        return None

    # ------------------------------------------------------------------ client
    def state(self) -> dict:
        """Révoltes annoncées ({régiment: s restantes}) et régiments qui ne peuvent pas se débander (idem)."""
        w = self.w
        return {"revolt": {int(r): round(float(self.revolt[r]), 1) for r in np.flatnonzero(self.revolt > 0)},
                "steady": {int(r): round(float(w.reg_steady[r]), 1) for r in
                           np.flatnonzero((w.reg_steady > 0) & (w.reg_state == sim.REG_LINE))}}

    def info(self) -> dict:
        """De quoi afficher le risque AVANT le clic, avec les nombres du serveur (client : factions/empire.js)."""
        return {"empire": {"risk_at": list(RISK_AT), "risk": list(RISK), "speech": SPEECH_TENSION,
                           "repress": REPRESS_TENSION, "speech_r": SPEECH_R, "repress_pick": REPRESS_PICK,
                           "crier": sim.CRIER, "commissar": sim.COMMISSAR,
                           "tense": np.flatnonzero(TENSE).tolist()}}
