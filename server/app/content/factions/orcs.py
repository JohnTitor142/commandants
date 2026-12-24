"""Horde orque : la FUREUR (docs/FICHES_FACTIONS.md § 6). La jauge monte tant que le régiment se bat (il frappe ou est
frappé) et à chaque monstre tué ; hors combat, elle retombe. Effet de chaque cran : content/gauges.py, jauge « fury ».

- TAMBOURS de guerre : à portée de leur battement, la fureur baisse trois fois moins vite ; leur roulement la fait
  monter deux fois plus vite.
- Compétences : Cri de guerre, Hurlement, Fracas, Roulement, Saignée (content/abilities.py, `rule="orcs"`).
- IA : au début d'une vague, les loups vont chercher la horde puis rentrent, échauffés ; les tambours ne quittent jamais
  leur poste, au milieu de la ligne."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from ... import sim
from ..gauges import GAUGE_INDEX, GAUGES
from ..units import FURY, KIND_INDEX, KIND_SIZE
from .base import FactionRules

GRUNT, WOLF, DRUMMER = (KIND_INDEX[k] for k in ("grunt", "wolf", "drummer"))
AT = GAUGES[GAUGE_INDEX["fury"]].at
FULL = AT[-1]
RISE = 1.5                     # fureur par seconde au combat...
PER_KILL = 1.0                 # ... et par monstre tué (partagé entre ses tueurs, comme l'or)
RISE_MAX = 4.0                 # au plus par seconde, combat et tués ensemble
KILL_STOCK = 10.0              # tués pas encore comptés à cause de ce plafond : au plus tant (le reste est perdu)
FIGHT_MEMORY = 1.0             # s : un coup compte comme « au combat » pendant ce temps
COOL_AFTER = 5.0               # s hors combat avant que la fureur ne baisse...
COOL = 5.0                     # ... de tant par seconde
DRUM_R = 300.0                 # px : portée du battement des tambours
DRUM_COOL = 1.0 / 3.0          # ... baisse de la fureur multipliée par
ROLL_RISE = 2.0                # roulement : montée multipliée par
CRY = 25.0                     # cri de guerre : fureur donnée...
HOWL_HOLD = 15.0               # s sans baisse de fureur après un hurlement
SMASH_GROW = 2.0               # fracas : force x (1 + 2 x cran / 3), de x 1 à x 3
BLEED = 0.15                   # saignée : part des PV max perdue par chaque soldat (il n'en meurt jamais)
PICK_R = 150.0                 # px : on vise un régiment en cliquant au plus à cette distance de lui
# IA : sortie des loups, une par vague
SALLY_SEE = 450.0              # px : la horde est à cette distance de leur poste, ils partent
SALLY_FAR = 260.0              # px : ils ne s'éloignent pas plus de leur poste
SALLY_TIME = 15.0              # s au plus dehors
SALLY_MIN = 0.6                # part de l'effectif et du moral sous laquelle ils restent (ou rentrent)


class Orcs(FactionRules):
    id = "orcs"

    def __init__(self, world):
        super().__init__(world)
        n = len(world.reg_state)
        self.calm = np.full(n, np.inf)             # s depuis le dernier coup donné ou reçu
        self.busy = np.zeros(n, dtype=bool)        # s'est battu au pas précédent
        self.due = np.zeros(n)                     # fureur des tués, pas encore versée (RISE_MAX)
        self.hold = np.zeros(n)                    # hurlement : s sans baisse
        self.drummed = np.zeros(n, dtype=bool)     # à portée d'un tambour...
        self.rolled = np.zeros(n, dtype=bool)      # ... qui roule
        self.smashed: list[tuple[int, int, np.ndarray]] = []   # fracas : (pas, régiment, monstres frappés)
        self.sally = np.zeros(n)                   # IA : s de sortie restantes
        self.sallied = np.full(n, -1, dtype=np.int64)          # ... vague de la dernière sortie

    def new_regiment(self, r: int) -> None:
        self.calm[r], self.busy[r], self.due[r], self.hold[r] = np.inf, False, 0.0, 0.0
        self.sally[r], self.sallied[r] = 0.0, -1
        self.w.ai_lead[r] = self.w.reg_kind[r] == DRUMMER      # jamais envoyés boucher une brèche

    def _mine(self) -> np.ndarray:
        """Régiments orques en ligne, de tous les commandants (un mixte suit son type majoritaire)."""
        w = self.w
        return FURY[w.reg_kind] & ~w.reg_hero & (w.reg_state == sim.REG_LINE)

    def _within(self, regs: np.ndarray, r: int, dist: float) -> np.ndarray:
        """Régiments du masque `regs` dont le centre est à `dist` px de celui de `r` (lui compris)."""
        w = self.w
        i = np.flatnonzero(regs & (w.reg_alive > 0))
        return i[np.hypot(w.reg_cx[i] - w.reg_cx[r], w.reg_cy[i] - w.reg_cy[r]) <= dist]

    # ------------------------------------------------------------------ la jauge
    def fight(self, atk: np.ndarray, struck: np.ndarray) -> None:
        if not FURY[self.w.reg_kind].any():
            return
        r = self.w.reg[np.r_[atk, struck]]
        self.busy |= np.bincount(r[r >= 0], minlength=len(self.busy)) > 0

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        w = self.w
        mine = self._mine()
        if not mine.any():
            return
        foe = dead & (w.team == 1)
        k = foe[s_target[atk]]
        a, t = atk[k], s_target[atk[k]]
        n = np.bincount(t, minlength=len(dead))
        self.due += np.bincount(w.reg[a], weights=PER_KILL / n[t], minlength=len(self.due)) * mine
        for tick, r, hit in self.smashed:                       # tués par un fracas (personne d'autre ne les frappait)
            if tick + 1 == w.tick and mine[r]:
                self.due[r] += PER_KILL * float((foe[hit] & (n[hit] == 0)).sum())
        np.minimum(self.due, KILL_STOCK, out=self.due)

    def update(self, dt: float) -> None:
        w = self.w
        mine = self._mine()
        self.smashed = [s for s in self.smashed if s[0] + 1 >= w.tick]
        if not mine.any():
            return
        self.calm = np.where(self.busy, 0.0, self.calm + dt)
        self.busy[:] = False
        self.hold = np.maximum(self.hold - dt, 0.0)
        self.drummed[:] = self.rolled[:] = False
        for d in np.flatnonzero(mine & (w.reg_kind == DRUMMER) & ~w.reg_mixed & (w.reg_alive > 0)):
            near = self._within(mine, d, DRUM_R)
            self.drummed[near] = True
            if w.reg_buff[d] > 0:                               # (sa seule compétence à durée : le roulement)
                self.rolled[near] = True
        rise = np.where(self.calm < FIGHT_MEMORY, RISE, 0.0) * dt
        paid = np.minimum(self.due, RISE_MAX * dt - rise)
        self.due -= paid
        up = (rise + paid) * np.where(self.rolled, ROLL_RISE, 1.0)
        cooling = (self.calm > COOL_AFTER) & (self.hold <= 0)
        down = np.where(cooling, COOL * dt, 0.0) * np.where(self.drummed, DRUM_COOL, 1.0)
        w.reg_gauge[mine] = np.clip(w.reg_gauge + up - down, 0.0, FULL)[mine]

    # ------------------------------------------------------------------ compétences
    def _heat(self, regs: np.ndarray, value: np.ndarray | float) -> None:
        """Porte la fureur de ces régiments à `value`, et leur laisse COOL_AFTER s avant qu'elle ne retombe."""
        self.w.reg_gauge[regs] = np.minimum(FULL, value)
        self.calm[regs] = np.minimum(self.calm[regs], FIGHT_MEMORY)

    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        w = self.w
        if a.id == "howl":
            self.hold[r] = HOWL_HOLD
            return {}
        if a.id == "smash":
            hit = w.monsters_along(*w._front_line(r), a.zone)
            power = 1.0 + SMASH_GROW * float(w.reg_cran[r]) / len(AT)
            out = w._instant_ability(r, replace(a, rule="", damage=a.damage * power, knock=a.knock * power), x, y)
            if isinstance(out, dict):
                self.smashed.append((w.tick, r, hit))
                self.busy[r] = True                              # c'est un coup : ils sont au combat
            return out
        if a.id == "bloodletting":
            t = self.target_at(x, y)
            if t < 0:
                return "cliquez un régiment orque"
            if math.hypot(w.reg_cx[t] - w.reg_cx[r], w.reg_cy[t] - w.reg_cy[r]) > a.range:
                return "ce régiment est trop loin des chamans"
            if w.reg_gauge[t] >= FULL:
                return "ce régiment est déjà déchaîné"
            self._heat(np.array([t]), next(v for v in AT if v > w.reg_gauge[t]))
            mx, my = w.bleed_reg(t, BLEED)
            return {"at": [round(mx), round(my)], "target": t}
        near = self._within(self._mine(), r, a.radius)
        near = near[w.reg_gauge[near] < FULL]
        if a.id == "drumroll":
            near = near[near != r]
            if not len(near):
                return "aucun régiment orque à échauffer autour des tambours"
        elif not len(near):
            return "leur fureur est déjà au maximum"
        else:
            self._heat(near, w.reg_gauge[near] + CRY)
        return {"x": round(float(w.reg_cx[r])), "y": round(float(w.reg_cy[r])), "ring": a.radius}

    def target_at(self, x: float, y: float) -> int:
        """Régiment orque visé en cliquant (x, y) : le plus proche, d'un commandant quelconque, à moins de PICK_R px
        (-1 = aucun). Jumeau : `targetAt` dans client/src/factions/orcs.js."""
        w = self.w
        i = np.flatnonzero(self._mine() & (w.reg_alive > 0))
        if not len(i):
            return -1
        d = np.hypot(w.reg_cx[i] - x, w.reg_cy[i] - y)
        return int(i[np.argmin(d)]) if d.min() <= PICK_R else -1

    # ------------------------------------------------------------------ IA
    def ai_aim(self, r: int, a) -> bool | tuple[float, float] | None:
        w = self.w
        fighting = self._mine() & (self.calm < FIGHT_MEMORY) & (w.reg_gauge < FULL)
        if a.id == "howl":                                      # en sortie, ou pour garder une fureur qui va retomber
            return bool(self.sally[r] > 0 or (w.reg_gauge[r] >= AT[1] and 3.0 < self.calm[r] <= COOL_AFTER))
        if a.id == "war_cry":                                   # au contact, s'il profite à deux régiments ou à froid
            near = self._within(fighting, r, a.radius)
            return bool(fighting[r] and (len(near) >= 2 or w.reg_gauge[r] < AT[0]))
        if a.id == "drumroll":
            return len(self._within(fighting, r, a.radius)) >= 2
        if a.id == "bloodletting":                              # un régiment de mêlée IA au contact, encore en forme
            ok = fighting & w._contact & (w.ks[w.reg_kind, sim.REACH] < 60) & (w.reg_gauge < AT[1])
            ok &= np.array([o not in w.humans for o in w.reg_owner]) & (w.reg_morale > 50)
            near = self._within(ok, r, a.range)
            near = [t for t in near if self._health(t) > 0.7]
            if not near:
                return False
            t = max(near, key=lambda t: w.reg_gauge[t])
            return float(w.reg_cx[t]), float(w.reg_cy[t])
        return None

    def _health(self, r: int) -> float:
        """Part des PV qu'il reste aux soldats vivants du régiment."""
        w = self.w
        u = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        return float((w.hp[u] / w.ks[w.kind[u], sim.HP]).mean()) if len(u) else 0.0

    def ai(self, mask: np.ndarray) -> None:
        w = self.w
        for r in np.flatnonzero(mask & (w.reg_kind == DRUMMER) & ~w.reg_moving):
            if math.hypot(w.reg_cx[r] - w.home_x[r], w.reg_cy[r] - w.home_y[r]) > 2.0:
                self._go_home(int(r))
        wolves = np.flatnonzero(mask & (w.reg_kind == WOLF) & ~w.reg_mixed)
        if not len(wolves):
            return
        mons = np.flatnonzero(w.alive & (w.team == 1) & (w.ks[w.kind, sim.FLY] == 0))
        for r in wolves:
            self._sally(int(r), w.x[mons], w.y[mons])

    def _go_home(self, r: int) -> None:
        w = self.w
        w._send(r, w.home_x[r], w.home_y[r], w.home_face[r], int(w.home_files[r]))

    def _sally(self, r: int, mx: np.ndarray, my: np.ndarray) -> None:
        """Loups d'une IA : quand la horde approche, ils vont à sa rencontre (une fois par vague), se battent jusqu'à
        être enragés, puis rentrent à leur poste."""
        w = self.w
        hx, hy = float(w.home_x[r]), float(w.home_y[r])
        fit = (w.phase == sim.PHASE_WAVE and w.reg_cover[r] < 0 and w.reg_gauge[r] < AT[1]
               and w.reg_alive[r] >= SALLY_MIN * KIND_SIZE[WOLF] and w.reg_morale[r] >= SALLY_MIN * 100.0)
        if self.sally[r] > 0:
            self.sally[r] -= sim.AI_EVERY / sim.TICK_RATE
            if not fit or self.sally[r] <= 0:
                self.sally[r] = 0.0
                w.ai_lead[r] = False
                if w.reg_cover[r] < 0:
                    self._go_home(r)
                return
        elif not fit or self.sallied[r] == w.wave or w.reg_moving[r] or not len(mx) \
                or np.hypot(mx - hx, my - hy).min() > SALLY_SEE:
            return
        else:
            self.sally[r], self.sallied[r], w.ai_lead[r] = SALLY_TIME, w.wave, True
        if w._contact[r] or not len(mx):
            return
        i = int(np.argmin(np.hypot(mx - w.reg_cx[r], my - w.reg_cy[r])))
        dx, dy = float(mx[i]) - hx, float(my[i]) - hy
        d = math.hypot(dx, dy)
        go = min(d, SALLY_FAR)
        tx, ty = (hx + dx / d * go, hy + dy / d * go) if d > 1.0 else (hx, hy)
        if math.hypot(tx - w.reg_tx[r], ty - w.reg_ty[r]) > 40.0:
            w._send(r, tx, ty, math.atan2(dy, dx), int(w.home_files[r]))

    # ------------------------------------------------------------------ client
    def state(self) -> dict:
        """`fury` : {régiment: 1 = un tambour retient sa fureur, 2 = hurlement (elle ne baisse pas), 3 = roulement}."""
        mine = self._mine() & (self.w.reg_alive > 0)
        if not mine.any():
            return {}
        code = np.where(self.rolled, 3, np.where(self.hold > 0, 2, np.where(self.drummed, 1, 0)))
        return {"fury": {int(r): int(code[r]) for r in np.flatnonzero(mine & (code > 0))}}

    def info(self) -> dict:
        return {"fury": {"drummer": DRUMMER, "drum_r": DRUM_R, "pick_r": PICK_R}}
