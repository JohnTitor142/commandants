"""Morts-vivants : l'ÉCONOMIE DES CADAVRES (docs/FICHES_FACTIONS.md § 7). Tout ce qui meurt au sol, monstres compris,
laisse un cadavre pendant CORPSE_TTL s, dans UN stock commun à tous les commandants morts-vivants. Chaque cadavre ne
sert qu'une fois : relevé (nécromanciens, tout seuls), ou dépensé par une compétence (exploser, dévorer, bâtir,
s'armer).

Le stock est fait de tableaux de taille fixe (une place = un cadavre, `left` = 0 : place libre). Dépenser = remettre
`left` à zéro tout de suite : deux compétences lancées au même pas ne peuvent pas prendre le même corps. Une explosion
tue des monstres au pas SUIVANT ; leurs corps n'explosent pas d'eux-mêmes, il faut relancer la compétence.
Sans commandant mort-vivant dans la partie, la règle rend la main tout de suite.
"""
from __future__ import annotations

import math

import numpy as np

from ... import sim
from ..scores import healed
from ..units import KIND_INDEX
from .base import FactionRules

CORPSE_MAX = 800         # cadavres gardés au plus (tous confondus) : au-delà, les plus anciens sont remplacés
CORPSE_TTL = 30.0        # s
HAND_R = 250.0           # px : cadavres « à portée » d'un régiment, comptés depuis son centre...
RAISE_R = 420.0          # ... et d'un régiment de nécromanciens (relève : le corps ET le régiment à compléter)
RAISE_EVERY = 3.0        # s : chaque régiment de nécromanciens relève RAISE_N corps toutes les RAISE_EVERY s
RAISE_N = 3
RAISE_HP = 0.5           # part de ses PV d'un squelette relevé
SACRIFICE = 10           # squelettes qui tombent (un quart d'un régiment complet)
BLAST_R = 50.0           # px : zone d'UN corps qui explose
BLAST_DMG = 70.0         # dégâts d'un corps à chaque monstre de sa zone...
BLAST_STACK = 5          # ... un monstre n'en subit que tant à la fois (des corps entassés ne tuent pas un boss)
FEAST_HEAL = 0.4         # part des PV max rendue à une goule qui mange
WALL_COST = 10
ARMOR_COST = 8
ARMOR_HP = 2000.0        # dégâts absorbés par l'armure d'os d'un régiment
AI_KEEP = 15             # l'IA garde tant de cadavres pour la relève
SEND_EVERY = 10          # pas : cadavres apparus / disparus, aux joueurs morts-vivants
FULL_EVERY = 100         # pas : ... et la liste entière (joueur qui vient d'arriver ou de recharger la page)

# Cadavres qu'il faut à chaque type pour sa compétence
USERS = {KIND_INDEX["necromancer"]: 1, KIND_INDEX["ghoul"]: 1, KIND_INDEX["bonespear"]: WALL_COST,
         KIND_INDEX["revenant"]: ARMOR_COST}


class Undead(FactionRules):
    id = "undead"

    def __init__(self, world):
        super().__init__(world)
        n = len(world.reg_state)
        self.x, self.y, self.left = np.zeros(CORPSE_MAX), np.zeros(CORPSE_MAX), np.zeros(CORPSE_MAX)
        self.kind = np.zeros(CORPSE_MAX, dtype=np.int64)          # type du mort
        self.num = np.zeros(CORPSE_MAX, dtype=np.int64)           # numéro du cadavre (une place resservira)
        self.sent = np.zeros(CORPSE_MAX, dtype=np.int64)          # ... tel que les joueurs le connaissent (0 = aucun)
        self.count = 0
        self.dirty = False                                        # des corps viennent d'être dépensés : le dire vite
        self.raise_cd = np.zeros(n)
        self.armor = np.zeros(n)                                  # dégâts que l'armure d'os absorbe encore
        self.fed = np.ones(n)                                     # part des goules qui ont mangé (festin en cours)

    def new_regiment(self, r: int) -> None:
        self.raise_cd[r], self.armor[r], self.fed[r] = 0.0, 0.0, 1.0

    # ------------------------------------------------------------------ le stock
    def _active(self) -> bool:
        """Un commandant mort-vivant, ou un Roi-liche (content/lich.py) qui se sert dans le même stock."""
        return self.id in self.w.faction or bool(self.w.liches.list)

    def add(self, x: np.ndarray, y: np.ndarray, kind: np.ndarray) -> None:
        """Nouveaux cadavres : aux places libres, puis à celles des plus anciens (moins de temps restant)."""
        x, y, kind = x[-CORPSE_MAX:], y[-CORPSE_MAX:], kind[-CORPSE_MAX:]
        n = len(x)
        s = np.argsort(self.left, kind="stable")[:n]
        self.x[s], self.y[s], self.kind[s], self.left[s] = x, y, kind, CORPSE_TTL
        self.num[s] = self.count + 1 + np.arange(n)
        self.count += n

    def near(self, x: float, y: float, r: float) -> np.ndarray:
        """Places des cadavres du rayon, du plus proche au plus lointain."""
        s = np.flatnonzero(self.left > 0)
        d = np.hypot(self.x[s] - x, self.y[s] - y)
        s, d = s[d <= r], d[d <= r]
        return s[np.argsort(d, kind="stable")]

    def in_reach(self, r: int) -> np.ndarray:
        """Cadavres à portée d'un régiment, les plus proches d'abord."""
        w = self.w
        return self.near(float(w.reg_cx[r]), float(w.reg_cy[r]),
                         RAISE_R if w.reg_kind[r] == sim.NECROMANCER else HAND_R)

    def spend(self, s: np.ndarray) -> list[list[int]]:
        """Dépense ces cadavres pour de bon ; renvoie leurs positions (effet visuel)."""
        self.left[s] = 0.0
        self.dirty = True
        return [[round(float(x)), round(float(y))] for x, y in zip(self.x[s], self.y[s], strict=True)]

    # ------------------------------------------------------------------ à chaque pas
    def update(self, dt: float) -> None:
        w = self.w
        if not self._active():
            return
        np.maximum(self.left - dt, 0.0, out=self.left)
        np.maximum(self.raise_cd - dt, 0.0, out=self.raise_cd)
        calm = w.reg_buff <= 0                                    # plus d'effet en cours : armure et festin finis
        self.armor[calm], self.fed[calm] = 0.0, 1.0
        hungry = self.fed < 1.0                                   # festin partagé : seules les goules repues enragent
        if hungry.any():
            atk = w.reg_mul[hungry, 0]
            w.f_atk[hungry] *= (1.0 + (atk - 1.0) * self.fed[hungry]) / atk
        self._raise()
        self._tell()

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        w = self.w
        if not self._active():
            return
        d = np.flatnonzero(dead & (w.team != sim.VAMPIRE))        # (un vampire tombe en poussière)
        k = w.kind[d]
        d = d[~sim.IS_BOSS[k] & ~sim.CAMPS[k] & (k != sim.RISEN) & (w.ks[k, sim.FLY] <= 0) & (k != sim.HERO)]
        if len(d):
            self.add(w.x[d], w.y[d], w.kind[d])

    def _raise(self) -> None:
        """Relève : chaque régiment de nécromanciens en ligne et prêt complète les régiments de SQUELETTES entamés de
        son commandant, le plus entamé d'abord, avec les corps les plus proches de ce régiment. Jamais au-delà de
        l'effectif (recrues attendues comprises)."""
        w = self.w
        ready = np.flatnonzero((w.reg_kind == sim.NECROMANCER) & (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0)
                               & ~w.reg_mixed & (self.raise_cd <= 0))
        if not len(ready) or not (self.left > 0).any():
            return
        pts = []
        bones = np.flatnonzero((w.reg_kind == sim.SKELETON) & (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0)
                               & ~w.reg_mixed)
        for n in ready:
            nx, ny, todo = float(w.reg_cx[n]), float(w.reg_cy[n]), RAISE_N
            mine = bones[(w.reg_owner[bones] == w.reg_owner[n])
                         & (np.hypot(w.reg_cx[bones] - nx, w.reg_cy[bones] - ny) < RAISE_R)]
            for r in mine[np.argsort(w.reg_alive[mine], kind="stable")]:
                room = min(todo, int(w.reg_cap[r] - w.reg_alive[r]) - len(w.reg_todo[r]))
                if room <= 0:
                    continue
                s = self.near(nx, ny, RAISE_R)
                s = s[np.argsort(np.hypot(self.x[s] - w.reg_cx[r], self.y[s] - w.reg_cy[r]), kind="stable")][:room]
                up = []
                for c in s:
                    i = w._spawn(0, sim.SKELETON, float(self.x[c]), float(self.y[c]), reg=int(r),
                                 slot=int(w.reg_alive[r]))
                    if i < 0:                                     # plus de place dans la partie : le corps reste
                        break
                    w.hp[i] = w.ks[sim.SKELETON, sim.HP] * RAISE_HP
                    w.join_xp(r)
                    w.reg_alive[r] += 1
                    up.append(c)
                pts += self.spend(np.array(up, dtype=np.int64)) if up else []
                todo -= len(up)
            if todo < RAISE_N:
                self.raise_cd[n] = RAISE_EVERY
        if pts:
            w.emit_fx({"t": "raise", "pts": pts})

    def _tell(self) -> None:
        """Cadavres utilisables, aux seuls joueurs morts-vivants : ceux qui apparaissent [place, x, y] et les places qui
        se vident ; de temps en temps la liste entière (`full`)."""
        w = self.w
        full = w.tick % FULL_EVERY == 0
        if not (full or self.dirty or w.tick % SEND_EVERY == 0):
            return
        self.dirty = False
        who = [o for o in w.humans if w.faction[o] == self.id]
        if not who:
            return
        now = np.where(self.left > 0, self.num, 0)
        new = np.flatnonzero((now > 0) & (full | (now != self.sent)))
        gone = np.flatnonzero((now == 0) & (self.sent > 0))
        self.sent = now
        if not (full or len(new) or len(gone)):
            return
        msg = {"t": "corpses", "full": full, "gone": [] if full else gone.tolist(),
               "add": np.stack([new, np.round(self.x[new]), np.round(self.y[new])], axis=1).astype(int).tolist()}
        w.private_out += [(o, msg) for o in who]

    # ------------------------------------------------------------------ compétences
    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        return getattr(self, "_" + a.id)(r, a, x, y)

    def _sacrifice(self, r: int, a, x, y) -> dict | str:
        """Les derniers rangs tombent : la ligne de front ne s'ouvre pas. Ni moral perdu, ni régiment anéanti."""
        w = self.w
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        if len(men) <= SACRIFICE:
            return "il ne reste pas assez de squelettes"
        men = men[np.argsort(-w.slot[men], kind="stable")][:SACRIFICE]
        self.add(w.x[men], w.y[men], w.kind[men])
        w.alive[men] = False
        w.reg_alive[r] -= SACRIFICE
        self.dirty = True
        return {}

    def _bone_wall(self, r: int, a, x: float, y: float) -> dict | str:
        s = self.in_reach(r)
        if len(s) < WALL_COST:
            return f"il faut {WALL_COST} cadavres à portée ({len(s)} pour l'instant)"
        out = self.w._barricade(r, a, x, y)
        return out if isinstance(out, str) else out | {"bodies": self.spend(s[:WALL_COST])}

    def _bone_armor(self, r: int, a, x, y) -> dict | str:
        s = self.in_reach(r)
        if len(s) < ARMOR_COST:
            return f"il faut {ARMOR_COST} cadavres à portée ({len(s)} pour l'instant)"
        self.armor[r] = ARMOR_HP
        return {"bodies": self.spend(s[:ARMOR_COST])}

    def _feast(self, r: int, a, x, y) -> dict | str:
        """Chaque goule mange un corps, les plus blessées d'abord s'il n'y en a pas pour toutes."""
        w = self.w
        s = self.in_reach(r)
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        if not len(s) or not len(men):
            return "aucun cadavre à portée"
        eat = men[np.argsort(w.hp[men], kind="stable")][:len(s)]
        top = w.ks[w.kind[eat], sim.HP]
        healed(w, eat, FEAST_HEAL * top, w.reg_owner[r], w.kind[eat])
        self.fed[r] = len(eat) / len(men)
        return {"bodies": self.spend(s[:len(eat)])}

    def _blast(self, x: float, y: float, radius: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(corps de la zone, monstres touchés, nombre de corps qui touchent chacun, plafonné)."""
        s = self.near(x, y, radius)
        mons = self.w.monsters_near(x, y, radius + BLAST_R)
        d = np.hypot(self.w.x[mons][:, None] - self.x[s], self.w.y[mons][:, None] - self.y[s])
        n = np.minimum((d <= BLAST_R).sum(axis=1), BLAST_STACK)
        return s, mons[n > 0], n[n > 0]

    def _corpse_blast(self, r: int, a, x: float, y: float) -> dict | str:
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        d = math.hypot(x - cx, y - cy)
        if d > a.range:                                           # trop loin : ramené au bord, comme l'aperçu
            x, y = cx + (x - cx) * a.range / d, cy + (y - cy) * a.range / d
        s, hit, n = self._blast(x, y, a.radius)
        if not len(s):
            return "aucun cadavre dans la zone visée"
        if not len(hit):
            return "aucun monstre près de ces cadavres"
        owner = int(w.reg_owner[r])
        force = float(w.reg_alive[r]) / float(w.reg_cap[r]) * w.res_atk[owner, w.reg_kind[r]]
        w.hit_units(owner, hit, n * BLAST_DMG * force)
        return {"at": [round(x), round(y)], "bodies": self.spend(s)}

    def hurt(self, loss: np.ndarray) -> None:
        """Armure d'os : elle encaisse les dégâts de tout le régiment jusqu'à ce qu'elle soit usée, puis tombe."""
        w = self.w
        for r in np.flatnonzero(self.armor > 0):
            men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
            total = float(loss[men].sum())
            if total <= 0:
                continue
            kept = min(total, float(self.armor[r]))
            loss[men] *= 1.0 - kept / total
            self.armor[r] -= kept
            if self.armor[r] <= 1e-6:
                self.armor[r] = 0.0
                w.reg_buff[r] = 1e-9                              # usée avant la fin : l'effet s'arrête au pas suivant

    # ------------------------------------------------------------------ IA
    def ai_aim(self, r: int, a) -> bool | tuple[float, float] | None:
        """Elle garde AI_KEEP cadavres tant qu'elle a des nécromanciens pour les relever, et ne sacrifie personne."""
        w = self.w
        if a.id == "sacrifice":
            return False
        s = self.in_reach(r)
        necro = ((w.reg_kind == sim.NECROMANCER) & (w.reg_owner == w.reg_owner[r]) & (w.reg_state == sim.REG_LINE)
                 & (w.reg_alive > 0)).any()
        spare = len(s) - (AI_KEEP if necro else 0)
        if spare < USERS[int(w.reg_kind[r])]:
            return False
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        if a.id == "corpse_blast":
            best, at = sim.AI_ABILITY_MIN - 1, False
            aim = s[np.hypot(self.x[s] - cx, self.y[s] - cy) <= a.range]
            for c in aim[:: max(1, len(aim) // 12)]:              # une douzaine de points visés, chacun sur un corps
                px, py = float(self.x[c]), float(self.y[c])
                used, hit, _ = self._blast(px, py, a.radius)
                if len(hit) > best and len(used) <= spare:
                    best, at = len(hit), (px, py)
            return at
        mons = w.monsters_near(cx, cy, a.range or sim.AI_ABILITY_RANGE)
        if len(mons) < sim.AI_ABILITY_MIN:
            return False
        if a.id == "bone_wall":                                   # à mi-chemin de la horde, comme les ingénieurs
            return (float(w.x[mons].mean()) + cx) / 2, (float(w.y[mons].mean()) + cy) / 2
        if a.id == "feast":                                       # de quoi nourrir la moitié du régiment, sans entamer
            men = int(w.reg_alive[r])                             # ce qu'elle garde (chaque goule mange un corps)
            return 2 * len(s) >= men and min(men, len(s)) <= spare
        return True

    # ------------------------------------------------------------------ messages
    def state(self) -> dict:
        """`bodies` = cadavres à portée de chaque régiment qui sait s'en servir ; `bone` = armure d'os restante (%)."""
        w = self.w
        if not self._active():
            return {}
        regs = np.flatnonzero(np.isin(w.reg_kind, list(USERS)) & (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0)
                              & ~w.reg_loose)
        return {"bodies": {int(r): len(self.in_reach(r)) for r in regs},
                "bone": {int(r): math.ceil(100 * self.armor[r] / ARMOR_HP) for r in np.flatnonzero(self.armor > 0)}}

    def info(self) -> dict:
        return {"corpse": {"need": {int(k): n for k, n in USERS.items()},
                           "reach": {int(k): RAISE_R if k == sim.NECROMANCER else HAND_R for k in USERS}}}
