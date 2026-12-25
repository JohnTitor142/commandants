"""Nids de monstres (24/12/2026, docs/PLAN.md § 10, S4) : un objectif HORS de la base, à raser pendant qu'une partie de
l'armée tient la ligne.

Des nids naissent après les vagues NEST_FIRST, NEST_FIRST + NEST_EVERY…, par deux puis par trois (`births`), loin du
QG et à l'écart de la route de la horde. À
chaque vague il MÛRIT d'un cran (1 à NEST_LIFE) et lâche une couvée de plus en plus grosse, en plus de la vague ; au
début de la vague suivante il ÉCLOT : il disparaît et une reine araignée (mini-boss) marche sur le QG. Rasé avant, il
rapporte or et XP à TOUS les commandants (ceux qui ont tenu la ligne compris) et le reste de sa couvée est perdu.

Dans la simulation, un nid est un monstre immobile et sans attaque (type `nest`) : armes, sorts et tours le touchent
sans règle spéciale. Ses GARDES (`guard` : unité -> numéro du nid) restent autour de lui, sortent contre qui s'approche
ou lui tire dessus, et rejoignent la horde quand il disparaît. Ni lui ni eux ne comptent dans la vague (une vague peut
finir avec un nid debout). Les commandants IA ne vont pas aux nids : ils tiennent la ligne. Valeurs = premiers jets.

CORRUPTION : le sol pourrit lentement autour de chaque nid (`Creep`), jusqu'à atteindre la route de la horde si on le
laisse faire ; les monstres au sol y courent (CREEP_SPEED). Nid disparu : elle se retire."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import endless as el
from .units import HP, KIND_INDEX, REACH, UNITS

NEST, QUEEN = KIND_INDEX["nest"], KIND_INDEX["queen"]
CAMPS = np.array([u.id in ("nest", "phylactery") for u in UNITS])     # objectifs immobiles et sans attaque, par type
SPIDER, ORC, GOBLIN = KIND_INDEX["spider"], KIND_INDEX["orc"], KIND_INDEX["goblin"]
CELL, REG_ROUT = 32, 1             # mêmes valeurs que sim.py (qui importe ce module ; vérifié par test_nests)

NEST_FIRST, NEST_EVERY = 2, 2      # naissances à la fin des vagues 2, 4, 6…
BIRTHS = ((2, 2), (8, 3))          # (à partir de la vague, nids par naissance)
NEST_MAX = 7                       # nids debout à la fois
NEST_LIFE = 3                      # vagues pendant lesquelles il lâche sa couvée ; il éclot au début de la suivante
BROOD = (0.03, 0.04, 0.06)         # couvée de chaque vague, en part de la taille de base de cette vague
BROOD_EVERY, BROOD_PACKS = 2.0, 12     # s entre deux paquets, nombre de paquets
GUARDS, GUARDS_WAVE, GUARDS_MORE = 7, 1, 3   # gardes à la naissance, + tant par vague passée ; renforts à chaque cran
TOUGH, QUEEN_TOUGH = 0.10, 0.06    # solidité en plus par vague (dégâts reçus divisés d'autant)
NEST_BODY = 45.0                   # px : rayon du nid (la mêlée le frappe depuis son bord)
GUARD_RING = (55.0, 125.0)         # px : où se tiennent les gardes
GUARD_R, GUARD_FAR = 330.0, 900.0  # px autour du nid : ils sortent contre qui s'approche... ou, nid touché, le chassent
GUARD_MAD = 6.0                    # s : ... pendant tant de temps après chaque coup reçu
LOOT, LOOT_WAVE = 100.0, 10.0      # or de chaque commandant, + tant par vague
LOOT_XP, LOOT_XP_WAVE = 40.0, 6.0     # XP de chaque héros
CLEAR = 150.0                      # px sans obstacle autour du nid
ROAD_GAPS = (420.0, 260.0, 120.0)  # px : écart souhaité avec la route de la horde (le premier possible)
NEAR, FAR = (1200.0, 1500.0), 600.0    # distance au QG : 0,42 x celle des arrivées, dans ces bornes, + 0 à FAR
CREEP_START, CREEP_MAX = 90.0, 650.0   # px : rayon de la corruption à la naissance, au plus
CREEP_GROW, CREEP_FADE = 1.3, 25.0     # px/s : elle s'étend, puis se retire une fois le nid disparu
CREEP_SPEED = 1.3                      # x vitesse des monstres au sol qui la traversent


@dataclass
class Creep:
    id: int                        # numéro du nid
    x: float
    y: float
    r: float
    nest: bool = True              # son nid est encore là


@dataclass
class Nest:
    id: int
    unit: int
    x: float
    y: float
    born: int                      # vague qui venait de finir à sa naissance
    out: list[int] = field(default_factory=list)   # couvée de la vague en cours, pas encore lâchée
    pack: int = 1
    hp: float = 0.0
    mad: float = 0.0
    body: float = NEST_BODY        # px : rayon


class Nests:
    def __init__(self, world) -> None:
        self.w = world
        self.list: list[Nest] = []
        self.creep: list[Creep] = []
        self.guard = np.full(len(world.alive), -1, dtype=np.int64)
        self.hx, self.hy = np.zeros(len(world.alive)), np.zeros(len(world.alive))
        self.rng = np.random.default_rng(world.s.seed + 4243)
        self.seq = 0
        self.t = 0.0
        self.razed = 0

    # --- où
    def sites(self) -> np.ndarray:
        """Emplacements possibles [n, 2] maintenant : terrain libre et accessible à pied, à bonne distance du QG, loin
        des arrivées, des gisements, des bâtiments, des autres nids et, si possible, de la route de la horde."""
        w = self.w
        x, y = (g.ravel() for g in np.meshgrid(np.arange(200.0, w.w - 199, 80), np.arange(200.0, w.h - 199, 80)))
        spawns = np.array([s[:2] for s in w.map.spawns], dtype=float).reshape(-1, 2)
        if not len(spawns):
            return np.zeros((0, 2))
        lo = float(np.clip(0.42 * np.hypot(spawns[:, 0] - w.bx, spawns[:, 1] - w.by).min(), *NEAR))
        d = np.hypot(x - w.bx, y - w.by)
        ok = (d >= lo) & (d <= lo + FAR)
        for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
            for r in (0.0, CLEAR / 2, CLEAR):
                i = ((x + r * math.cos(a)) // CELL).astype(np.int64)
                j = ((y + r * math.sin(a)) // CELL).astype(np.int64)
                ok &= ~w.perch[i, j] & ~w.high[i, j] & ~w.ramp[i, j]
        built = np.flatnonzero(w.b_type >= 0)
        for px, py, gap in ([(*s, 420.0) for s in spawns] + [(q[0], q[1], 300.0) for q in w.map.deposits]
                            + [(n.x, n.y, 650.0) for n in self.camps()]
                            + [(w.b_x[b], w.b_y[b], 500.0) for b in built]):
            ok &= np.hypot(x - px, y - py) >= gap
        x, y = x[ok], y[ok]
        road = np.full(len(x), np.inf)
        for s in w.segs:
            t = np.clip((x - s[0]) * s[2] + (y - s[1]) * s[3], 0, s[4])
            road = np.minimum(road, np.hypot(x - s[0] - s[2] * t, y - s[1] - s[3] * t))
        for gap in ROAD_GAPS:
            if (road >= gap).any():
                return np.stack([x[road >= gap], y[road >= gap]], axis=1)
        return np.stack([x, y], axis=1)

    # --- calendrier
    def brood(self, n: Nest, wave: int) -> int:
        """Monstres que ce nid ajoute à la vague `wave` (1 = sa reine)."""
        age = wave - n.born
        if age > NEST_LIFE:
            return 1
        return round(self.w.wave_size(wave) * BROOD[age - 1]) if age >= 1 else 0

    def extra(self, wave: int) -> int:
        return sum(self.brood(n, wave) for n in self.list)

    def wave_end(self, wave: int) -> None:
        """La vague est finie, une autre suivra : renforts de garde, et peut-être une naissance."""
        for n in self.list:
            n.out = []
            self.guards_for(n, GUARDS_MORE)
        if self.w.s.nests and wave >= NEST_FIRST and (wave - NEST_FIRST) % NEST_EVERY == 0:
            for _ in range(min(self.births(wave), NEST_MAX - len(self.list))):
                self.born(wave)

    @staticmethod
    def births(wave: int) -> int:
        return max((n for first, n in BIRTHS if wave >= first), default=0)

    def born(self, wave: int, at: tuple[float, float] | None = None) -> Nest | None:
        w = self.w
        if at is None:
            sites = self.sites()
            if not len(sites):
                return None
            at = sites[int(self.rng.integers(len(sites)))]
        n = self.camp(NEST, float(at[0]), float(at[1]), wave)
        if n is None:
            return None
        w.u_taken[n.unit] = 1.0 / (1.0 + TOUGH * min(wave, el.TOP))
        self.list.append(n)
        self.creep.append(Creep(n.id, n.x, n.y, CREEP_START))
        self.guards_for(n, GUARDS + GUARDS_WAVE * min(wave, el.TOP))
        self._fx(n, "born")
        return n

    def camps(self) -> list[Nest]:
        """Tous les objectifs à raser : les nids, et les reliquaires d'un Roi-liche (content/lich.py)."""
        return self.list + self.w.liches.camps()

    def camp(self, kind: int, x: float, y: float, wave: int, body: float = NEST_BODY) -> Nest | None:
        """Pose un objectif immobile (None : plus de place dans la partie). Son numéro est unique."""
        u = self.w._spawn(1, kind, x, y)
        if u < 0:
            return None
        self.seq += 1
        n = Nest(self.seq, u, x, y, wave, hp=float(self.w.hp[u]), body=body)
        self.guard[u], self.hx[u], self.hy[u] = n.id, x, y
        return n

    def guards_for(self, n: Nest, count: int, kinds: tuple[int, ...] = (ORC, ORC, SPIDER, SPIDER, SPIDER)) -> None:
        for i in range(count):
            a, r = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(*GUARD_RING)
            x, y = n.x + r * math.cos(a), n.y + r * math.sin(a)
            u = self.w._spawn(1, kinds[i % len(kinds)], x, y)
            if u < 0:
                return
            self.guard[u], self.hx[u], self.hy[u] = n.id, x, y

    def wave_start(self, wave: int) -> None:
        for n in list(self.list):
            if wave - n.born > NEST_LIFE:
                self._hatch(n, wave)
                continue
            k = self.brood(n, wave)
            n.out = self.rng.choice([SPIDER, GOBLIN], size=k, p=[0.6, 0.4]).tolist()
            n.pack = max(1, math.ceil(k / BROOD_PACKS))

    def _hatch(self, n: Nest, wave: int) -> None:
        w = self.w
        w.alive[n.unit] = False
        self._gone(n)
        q = self._send(n, [QUEEN])
        if q:
            w.u_taken[q[0]] = 1.0 / (1.0 + QUEEN_TOUGH * min(wave, el.TOP))
        self._fx(n, "hatch")

    def _send(self, n: Nest, kinds: list[int]) -> list[int]:
        """Ces monstres sortent du nid et marchent sur le QG, par le terrain (pas par les chemins de la horde)."""
        out = []
        for k in kinds:
            a = self.rng.uniform(0, 2 * math.pi)
            u = self.w._spawn(1, k, n.x + 60 * math.cos(a), n.y + 60 * math.sin(a))
            if u < 0:
                break
            self.w.m_seg[u] = -1
            out.append(u)
        return out

    def _gone(self, n: Nest) -> None:
        self.list.remove(n)
        self.release(n)
        for c in self.creep:
            if c.id == n.id:
                c.nest = False

    def release(self, n: Nest) -> None:
        self.guard[self.guard == n.id] = -1                  # ses gardes rejoignent la horde

    def anger(self, n: Nest, dt: float) -> None:
        """Touché : ses gardes chassent pendant GUARD_MAD s celui qui lui tire dessus."""
        n.mad = GUARD_MAD if self.w.hp[n.unit] < n.hp - 1e-6 else max(0.0, n.mad - dt)
        n.hp = float(self.w.hp[n.unit])

    # --- à chaque pas
    def pending(self) -> int:
        return sum(len(n.out) for n in self.list)

    def step(self, dt: float) -> None:
        """Après les dégâts : nids rasés (butin), colère des gardes, couvées."""
        w = self.w
        for c in self.creep:
            c.r = min(CREEP_MAX, c.r + CREEP_GROW * dt) if c.nest else c.r - CREEP_FADE * dt
        self.creep = [c for c in self.creep if c.r > 0]
        self.t += dt
        drop = self.t >= BROOD_EVERY
        if drop:
            self.t = 0.0
        for n in list(self.list):
            if not w.alive[n.unit]:
                self._gone(n)
                self.razed += 1
                gold, xp = LOOT + LOOT_WAVE * n.born, LOOT_XP + LOOT_XP_WAVE * n.born
                for o, m in enumerate(w._gold_mult()):
                    w.grant_gold(o, gold * m)
                    w.grant_xp(o, xp)
                self._fx(n, "razed", gold=round(gold))
                w.relics.nest_razed(n.x, n.y)
                continue
            self.anger(n, dt)
            if drop and n.out:
                self._send(n, n.out[:n.pack])
                del n.out[:n.pack]

    def pace(self, x: np.ndarray, y: np.ndarray, fly: np.ndarray) -> np.ndarray | float:
        """x vitesse de ces monstres : ceux qui marchent sur la corruption courent."""
        if not self.creep:
            return 1.0
        on = np.zeros(len(x), dtype=bool)
        for c in self.creep:
            on |= (x - c.x) ** 2 + (y - c.y) ** 2 <= c.r * c.r
        return np.where(on & ~fly, CREEP_SPEED, 1.0)

    def reach(self, melee: np.ndarray, s_target: np.ndarray) -> None:
        """La mêlée sans autre cible frappe un nid depuis son bord (il est bien plus gros qu'un monstre)."""
        w = self.w
        for n in self.camps():
            free = melee[s_target[melee] < 0]
            d = np.hypot(w.x[free] - n.x, w.y[free] - n.y)
            s_target[free[d <= w.ks[w.kind[free], REACH] + n.body]] = n.unit

    def steer(self, mons: np.ndarray, dx: np.ndarray, dy: np.ndarray, sold: np.ndarray) -> None:
        """Gardes : sur l'intrus le plus proche du nid, sinon à leur place ; le nid ne bouge pas."""
        camps = self.camps()
        if not camps:
            return
        w = self.w
        g = self.guard[mons]
        foes = sold[(w.reg_state[w.reg[sold]] != REG_ROUT) & ~w.u_air[sold]]
        for n in camps:
            k = np.flatnonzero(g == n.id)
            gx, gy = self.hx[mons[k]], self.hy[mons[k]]
            d = np.hypot(w.x[foes] - n.x, w.y[foes] - n.y)
            if len(d) and d.min() <= (GUARD_FAR if n.mad > 0 else GUARD_R):
                f = foes[int(np.argmin(d))]
                out = ~CAMPS[w.kind[mons[k]]]
                gx, gy = np.where(out, w.x[f], gx), np.where(out, w.y[f], gy)
            ex, ey = gx - w.x[mons[k]], gy - w.y[mons[k]]
            home = np.hypot(ex, ey) < 12
            dx[k], dy[k] = np.where(home, 0.0, ex), np.where(home, 0.0, ey)

    def raid_spots(self, n: Nest, regs: list[int]) -> list[tuple[float, float, float]]:
        """Où poster ces régiments pour attaquer le nid, face à lui : (x, y, orientation). La mêlée au contact, les
        tireurs à portée ; côte à côte en éventail, du côté d'où ils viennent."""
        w = self.w
        side = math.atan2(float(np.mean(w.reg_cy[regs])) - n.y, float(np.mean(w.reg_cx[regs])) - n.x)
        reach = {r: float(w.ks[w.reg_kind[r], REACH]) for r in regs}
        out = {}
        for shoot in (False, True):
            group = [r for r in regs if (reach[r] >= 60) == shoot]
            rel = {r: (math.atan2(w.reg_cy[r] - n.y, w.reg_cx[r] - n.x) - side + math.pi) % (2 * math.pi) - math.pi
                   for r in group}
            for i, r in enumerate(sorted(group, key=lambda r: rel[r])):
                d = n.body + 5 if not shoot else max(float(w.least_reach(r)) + 60, min(0.75 * reach[r], 420.0))
                step = min(2 * math.pi / len(group), 1.3 if not shoot else 170 / d)
                a = side + (i - (len(group) - 1) / 2) * step
                while d > n.body + 5 and w.over_perch(n.x + d * math.cos(a), n.y + d * math.sin(a)):
                    d = max(n.body + 5, d - 30)               # rocher : on se rapproche
                out[r] = (n.x + d * math.cos(a), n.y + d * math.sin(a), a + math.pi)
        return [out[r] for r in regs]

    # --- messages
    def _fx(self, n: Nest, stage: str, **more) -> None:
        self.w.emit_fx({"t": "nest", "stage": stage, "id": n.id, "x": round(n.x), "y": round(n.y),
                        "dir": self.w._dir_name(n.x, n.y), "hatch": n.born + NEST_LIFE + 1, **more})

    def creep_state(self) -> list[list[int]]:
        """Taches de corruption : [numéro du nid, x, y, rayon]."""
        return [[c.id, round(c.x), round(c.y), round(c.r)] for c in self.creep]

    def state(self) -> list[dict]:
        """`hatch` : vague au début de laquelle il éclot ; `brood` : ce que le nid ajoute à la vague
        en cours, ou à la prochaine pendant la pause ; `stage` : taille à l'écran (1 à NEST_LIFE)."""
        w = self.w
        now = w.wave + 1 if w.phase == "pause" else w.wave
        return [{"id": n.id, "u": n.unit, "x": round(n.x), "y": round(n.y), "dir": w._dir_name(n.x, n.y),
                 "hp": max(1, math.ceil(100 * n.hp / float(w.ks[NEST, HP]))),
                 "stage": min(NEST_LIFE, max(1, now - n.born)), "hatch": n.born + NEST_LIFE + 1,
                 "brood": self.brood(n, now), "guards": int((w.alive & (self.guard == n.id)).sum()) - 1}
                for n in self.list]
