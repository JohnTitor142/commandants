"""Elfes : la MARQUE (docs/FICHES_FACTIONS.md § 4). Un état par MONSTRE (`World.mark_t`, s restantes, remis à zéro quand
son numéro resservira) : elle ne fait rien seule, les autres unités l'exploitent, quel que soit leur commandant.

- Veilleurs : chaque flèche visible MARQUE sa cible ; « Désigner » marque une zone.
- Les autres tireurs elfes visent d'abord un monstre marqué. Les Veilleurs, eux, visent d'abord un monstre PAS ENCORE
  marqué : mesuré le 23/12/2026, un régiment tient ainsi 25 à 35 marques sur une horde ; en visant les marqués (ou au
  plus proche), ils reposent sans fin les mêmes : 1 à 3 marques, rien à concentrer ni à faire éclater.
- Tout elfe : dégâts x UNMARKED contre un monstre sans marque. Un allié non elfe : x ALLY contre un marqué.
- Sentinelles x SENTINEL_MARK, cerfs x STAG_MARK en charge, arcanistes : leur zone déborde sur les marqués voisins.
- Tuer un marqué soigne le garde-lame qui le frappait et allonge sa danse ; un marqué qui meurt près des Gardiens de
  l'arbre soigne les elfes proches. La détonation, elle, CONSOMME les marques.

Coût : rien sans elfe en jeu ; sans marque, seulement le x UNMARKED.
"""
from __future__ import annotations

import math

import numpy as np

from ... import sim
from .. import scores as sc
from ..units import HP, KIND_INDEX, NK, REACH, SHOT_PERIOD
from .base import FactionRules

MARK_TIME = 8.0                # s : durée d'une marque (la reposer la prolonge, sans cumul)
UNMARKED = 0.85                # x dégâts des elfes contre un monstre sans marque
ALLY = 1.1                     # x dégâts des soldats et héros non elfes contre un marqué
SENTINEL_MARK = 1.5            # x dégâts des Sentinelles contre un marqué
STAG_MARK = 2.0                # x dégâts d'une CHARGE de cerfs contre un marqué
SPILL = 0.4                    # arcanistes : part de leur zone qui déborde sur les marqués des cases voisines
BLADE_HEAL = 0.08              # part de ses PV rendue au garde-lame qui frappait un marqué quand il meurt
DANCE_MORE = 0.5               # s de danse des lames en plus par marqué tué...
DANCE_MAX = 12.0               # ... durée totale au plus
PRECISION = 4.0                # un tir de précision = 4 tirs ordinaires
BLAST_REACH = 260.0            # px autour des Arcanistes : les marques qui éclatent
BLAST_R = 40.0                 # px : zone de chaque éclat
BLAST_DAMAGE = 80.0            # dégâts d'un éclat (régiment au complet)
BLAST_STACK = 4                # éclats qui comptent au plus sur un même monstre
SAP_R = 250.0                  # px autour des Gardiens de l'arbre : marqués qui nourrissent, elfes soignés
SAP_HEAL = 0.03                # part des PV rendue par marqué mort...
SAP_MAX = 0.2                  # ... au plus par pas (détonation)
BLOOM_HEAL = 0.06              # compétence Sève : part des PV rendue par seconde aux alliés
GHOST_R = 500.0                # px : distance à laquelle les cerfs repèrent un groupe marqué
GHOST_GROUP = 90.0             # px : rayon d'un groupe
AI_BLAST = 12                  # l'IA fait éclater à partir de 12 marques
AI_GHOST = 8                   # ... et charge un groupe d'au moins 8 marqués, pas trop loin de son poste
AI_GHOST_R = 260.0
MAX_PTS = 80                   # points dessinés au plus par effet

SENTINEL, BLADE, WATCHER, ARCANIST, STAG, WARDEN = (
    KIND_INDEX[k] for k in ("sentinel", "blade", "watcher", "arcanist", "stag", "treewarden"))
ELF = np.zeros(NK, dtype=bool)
ELF[[SENTINEL, BLADE, WATCHER, ARCANIST, STAG, WARDEN]] = True
SEEKS = np.zeros(NK, dtype=bool)           # tireurs qui visent d'abord un marqué
SEEKS[[SENTINEL, ARCANIST, WARDEN]] = True


def pack(ids: np.ndarray) -> list[int]:
    """Numéros croissants envoyés en ÉCARTS (deux fois plus court ; lu par client/src/factions/elfes.js unpack)."""
    return np.diff(np.sort(ids), prepend=0).tolist()


class Elfes(FactionRules):
    id = "elfes"

    def __init__(self, world):
        super().__init__(world)
        n = len(world.reg_state)
        self.on = False                                      # des elfes en jeu ?
        self.ids = np.zeros(0, dtype=np.int64)               # monstres marqués, vivants, au début du pas
        self.dance = np.zeros(n)                             # s ajoutées à la danse des lames en cours
        self.prey: dict[int, np.ndarray] = {}                # charge fantôme en cours : régiment -> groupe visé
        self.goal: dict[int, tuple[float, float]] = {}       # ... et où il va (un autre ordre l'annule)
        self.sap: list[list[int]] = []                       # soins à montrer : [x, y] ou [x, y, vers x, vers y]

    def new_regiment(self, r: int) -> None:
        self.dance[r] = 0.0
        self._end_ghost(r)

    # ------------------------------------------------------------------ marque
    def mark(self, units: np.ndarray) -> None:
        self.w.mark_t[units] = MARK_TIME

    def _marked_near(self, x: float, y: float, radius: float) -> np.ndarray:
        """Monstres marqués, vivants, à cette distance (lus à l'instant : une compétence arrive entre deux pas)."""
        w = self.w
        ids = np.flatnonzero((w.mark_t > 0) & w.alive & (w.team == 1))
        return ids[np.hypot(w.x[ids] - x, w.y[ids] - y) <= radius]

    def update(self, dt: float) -> None:
        w = self.w
        self.on = bool((ELF[w.reg_kind] & (w.reg_state != sim.REG_EMPTY)).any())
        ids = np.flatnonzero(w.mark_t > 0)
        if len(ids):
            w.mark_t[ids] = np.where(w.alive[ids], np.maximum(w.mark_t[ids] - dt, 0.0), 0.0)
            ids = ids[w.mark_t[ids] > 0]
        self.ids = ids
        if not self.on:
            return
        for r in list(self.prey):
            self._ride(r)
        for r in np.flatnonzero((w.reg_kind == WARDEN) & (w.reg_state == sim.REG_LINE) & (w.reg_buff > 0)):
            self._heal(self._allies(r, elves=False), BLOOM_HEAL * dt, r)
        if self.sap and w.tick % 5 == 0:
            w.emit_fx({"t": "elf", "heal": self.sap[-MAX_PTS:]})
            self.sap = []

    # ------------------------------------------------------------------ combat
    def aim(self, melee: np.ndarray, ranged: np.ndarray, reach: np.ndarray, least: np.ndarray,
            s_target: np.ndarray) -> None:
        w = self.w
        if not self.on or not len(self.ids):
            return
        kinds = w.kind[ranged]
        self._first(np.flatnonzero(SEEKS[kinds]), self.ids, ranged, reach, least, s_target)
        k = np.flatnonzero(kinds == WATCHER)
        if len(k):
            self._first(k, np.flatnonzero(w.alive & (w.team == 1) & (w.mark_t <= 0)), ranged, reach, least, s_target)
        if self.prey:                                        # charge fantôme : rien ne les retient avant les marqués
            m = melee[w.reg_pass[w.reg[melee]]]
            s_target[m] = sim._nearest_in_reach(w.x, w.y, m, w.ks[w.kind[m], REACH], self.ids, sim.CELL, w.w, w.h)

    def _first(self, k: np.ndarray, prey: np.ndarray, ranged: np.ndarray, reach: np.ndarray, least: np.ndarray,
               s_target: np.ndarray) -> None:
        """Les tireurs `ranged[k]` visent le plus proche de `prey` à leur portée (-1 : personne)."""
        w = self.w
        if len(k):
            rings = min(6, max(1, math.ceil(float(reach[k].max()) / 128.0)))
            s_target[ranged[k]] = sim._nearest_in_reach(w.x, w.y, ranged[k], reach[k], prey, 128, w.w, w.h, rings,
                                                        least[k])

    def strike(self, atk: np.ndarray, target: np.ndarray, boost: np.ndarray) -> None:
        """Dégâts de chaque soldat selon que SA cible est marquée ou non."""
        w = self.w
        k = w.kind[atk]
        if not len(self.ids):
            if self.on:
                boost[ELF[k]] *= UNMARKED
            return
        marked = w.mark_t[target] > 0
        out = np.where(ELF[k], np.where(marked, 1.0, UNMARKED), np.where(marked, ALLY, 1.0))
        if self.on:
            out[marked & (k == SENTINEL)] = SENTINEL_MARK
            out[marked & (k == STAG) & (w.reg_charge[w.reg[atk]] > 0)] = STAG_MARK
        boost *= out

    def zone(self, dmg: np.ndarray, mag: np.ndarray, cell: np.ndarray, power: np.ndarray, mons: np.ndarray,
             m_cell: np.ndarray, rows: int) -> list[tuple] | None:
        """Corrige les dégâts de zone déjà comptés (`power` par tireur, dans la case `cell` de sa cible)."""
        w = self.w
        elf = ELF[w.kind[mag]]
        if not len(self.ids) and not elf.any():
            return None
        parts, spill = [], []                                # (monstres, cases d'où déborde la zone)
        size = (w.w // sim.SPLASH_CELL + 1) * rows
        marked = w.mark_t[mons] > 0
        if elf.any():
            burst = np.bincount(cell[elf], weights=power[elf], minlength=size)
            dmg[mons[~marked]] += (UNMARKED - 1.0) * burst[m_cell[~marked]]
            hit, mc = mons[marked], m_cell[marked]           # arcanistes : la zone déborde sur les marqués des 8 cases
            for ox in (-1, 0, 1):                            # voisines
                for oy in (-1, 0, 1):
                    if (ox or oy) and len(hit):
                        c, row = mc + ox * rows + oy, mc % rows + oy
                        ok = (c >= 0) & (c < size) & (row >= 0) & (row < rows)
                        dmg[hit[ok]] += SPILL * burst[c[ok]]
                        spill.append((hit[ok], c[ok]))
            who = w.reg_owner[w.reg[mag]] * sc.N_SRC + w.kind[mag]
            for g in np.unique(who[elf]) if spill else ():
                mine = elf & (who == g)
                own = np.bincount(cell[mine], weights=power[mine], minlength=size)
                for prey, c in spill:
                    on = own[c] > 0
                    parts.append((prey[on], np.full(on.sum(), g // sc.N_SRC), np.full(on.sum(), g % sc.N_SRC),
                                  SPILL * own[c[on]]))
        if marked.any() and not elf.all():
            other = np.bincount(cell[~elf], weights=power[~elf], minlength=size)
            dmg[mons[marked]] += (ALLY - 1.0) * other[m_cell[marked]]
        return parts

    def shots(self, men: np.ndarray, target: np.ndarray) -> None:
        if self.on:
            self.mark(target[self.w.kind[men] == WATCHER])

    def kills(self, atk: np.ndarray, s_target: np.ndarray, dead: np.ndarray) -> None:
        w = self.w
        if not len(self.ids) or not self.on:
            return
        gone = self.ids[dead[self.ids]]
        if not len(gone):
            return
        fell = np.zeros(sim.CAP, dtype=bool)
        fell[gone] = True
        b = atk[(w.kind[atk] == BLADE) & fell[s_target[atk]] & ~dead[atk]]
        if len(b):
            self._heal(b, BLADE_HEAL)
            self.sap += np.stack([w.x[b], w.y[b]], axis=1).astype(int).tolist()
            pairs = np.unique(np.stack([w.reg[b], s_target[b]]), axis=1)      # un marqué compte une fois par régiment
            slain = np.bincount(pairs[0], minlength=len(self.dance))
            for r in np.flatnonzero((slain > 0) & (w.reg_buff > 0)):
                more = min(slain[r] * DANCE_MORE, DANCE_MAX - sim.KIND_ABILITIES[BLADE][0].duration - self.dance[r])
                w.reg_buff[r] += more
                self.dance[r] += more
        for r in np.flatnonzero((w.reg_kind == WARDEN) & (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0)):
            cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
            near = gone[np.hypot(w.x[gone] - cx, w.y[gone] - cy) <= SAP_R]
            if len(near):
                healed = self._heal(self._allies(r, elves=True), min(SAP_MAX, SAP_HEAL * len(near)), r)
                if healed:
                    self.sap += [[int(x), int(y), int(cx), int(cy)] for x, y in zip(w.x[near], w.y[near], strict=True)]

    # ------------------------------------------------------------------ soins
    def _allies(self, r: int, elves: bool) -> np.ndarray:
        """Soldats en ligne (pas les héros) à moins de SAP_R du régiment `r` ; seulement les elfes si `elves`."""
        w = self.w
        s = np.flatnonzero(w.alive & (w.team == 0) & (np.hypot(w.x - w.reg_cx[r], w.y - w.reg_cy[r]) <= SAP_R))
        ok = ~w.reg_hero[w.reg[s]] & (w.reg_state[w.reg[s]] == sim.REG_LINE)
        return s[ok & ELF[w.kind[s]]] if elves else s[ok]

    def _heal(self, units: np.ndarray, part: float, by: int = -1) -> bool:
        """Rend cette part de leurs PV max à ces soldats ; False si aucun n'était blessé. `by` : régiment qui soigne
        (-1 = chacun se soigne lui-même)."""
        w = self.w
        units = units[(w.hp[units] > 0) & (w.hp[units] < w.ks[w.kind[units], HP])]
        who = w.reg[units] if by < 0 else by
        sc.healed(w, units, part * w.ks[w.kind[units], HP], w.reg_owner[who],
                  w.kind[units] if by < 0 else w.reg_kind[by])
        return len(units) > 0

    # ------------------------------------------------------------------ compétences
    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        return getattr(self, "_" + a.id)(r, a, x, y)

    def _designate(self, r: int, a, x: float, y: float) -> dict | str:
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        k = min(1.0, a.range / max(math.hypot(x - cx, y - cy), 1e-6))        # trop loin : ramené à la portée
        x, y = cx + (x - cx) * k, cy + (y - cy) * k
        hit = w.monsters_near(x, y, a.radius)
        if not len(hit):
            return "aucun monstre dans le cercle"
        self.mark(hit)
        return {"at": [round(x), round(y)], "r": a.radius, "marks": pack(hit)}

    def _precision(self, r: int, a, x, y) -> dict | str:
        w = self.w
        ids = self._marked_near(float(w.reg_cx[r]), float(w.reg_cy[r]), w.ks[SENTINEL, REACH] * 2)
        secs = PRECISION * SHOT_PERIOD[SENTINEL] * SENTINEL_MARK * w.res_atk[w.reg_owner[r], SENTINEL]
        return {} if w._salvo(r, secs, ids) else "aucun monstre marqué à portée"

    def _detonation(self, r: int, a, x, y) -> dict | str:
        w = self.w
        cx, cy, owner = float(w.reg_cx[r]), float(w.reg_cy[r]), int(w.reg_owner[r])
        ids = self._marked_near(cx, cy, BLAST_REACH)
        if not len(ids):
            return "aucune marque à portée"
        near = w.monsters_near(cx, cy, BLAST_REACH + BLAST_R)
        n = np.zeros(len(near), dtype=np.int64)              # éclats reçus par chacun
        for part in np.array_split(ids, len(ids) // 256 + 1):
            n += (np.hypot(w.x[near][:, None] - w.x[part], w.y[near][:, None] - w.y[part]) <= BLAST_R).sum(axis=1)
        force = BLAST_DAMAGE * float(w.reg_alive[r]) / float(w.reg_cap[r]) * w.res_atk[owner, ARCANIST]
        w.hit_units(owner, near[n > 0], force * np.minimum(n[n > 0], BLAST_STACK))
        w.mark_t[ids] = 0.0
        shown = ids[np.linspace(0, len(ids) - 1, min(len(ids), MAX_PTS)).astype(int)]
        return {"blasts": np.stack([w.x[shown], w.y[shown]], axis=1).astype(int).tolist(), "br": BLAST_R,
                "r": BLAST_REACH, "n": len(ids)}

    def _blade_dance(self, r: int, a, x, y) -> dict | str:
        self.dance[r] = 0.0
        return {}

    def _sap(self, r: int, a, x, y) -> dict | str:
        w = self.w
        s = self._allies(r, elves=False)
        if not (w.hp[s] < w.ks[w.kind[s], HP]).any():
            return "personne à soigner autour"
        return {"bloom": SAP_R, "dur": a.duration}

    def _ghost_charge(self, r: int, a, x, y) -> dict | str:
        w = self.w
        ids = self._group(r)
        if not len(ids):
            return f"aucun monstre marqué à moins de {GHOST_R:.0f} px"
        tx, ty = float(w.x[ids].mean()), float(w.y[ids].mean())
        w.reg_queue[r].clear()
        w._send(r, tx, ty, math.atan2(ty - w.reg_cy[r], tx - w.reg_cx[r]), int(w.reg_files[r]))
        w.reg_hold[r] = False
        self.prey[r], self.goal[r] = ids, (float(w.reg_tx[r]), float(w.reg_ty[r]))
        w.reg_pass[r] = True
        return {"to": [round(tx), round(ty)]}

    def _group(self, r: int) -> np.ndarray:
        """Le plus gros groupe de marqués à moins de GHOST_R du régiment."""
        w = self.w
        ids = self._marked_near(float(w.reg_cx[r]), float(w.reg_cy[r]), GHOST_R)
        if not len(ids):
            return ids
        seeds = ids[np.linspace(0, len(ids) - 1, min(len(ids), 64)).astype(int)]
        close = np.hypot(w.x[ids][:, None] - w.x[seeds], w.y[ids][:, None] - w.y[seeds]) <= GHOST_GROUP
        return ids[close[:, int(np.argmax(close.sum(axis=0)))]]

    def _ride(self, r: int) -> None:
        """Charge fantôme en cours : l'objectif suit son groupe ; finie à l'arrivée, au bout du temps, ou sur un autre
        ordre."""
        w = self.w
        ids = self.prey[r] = self.prey[r][w.mark_t[self.prey[r]] > 0]
        if (w.reg_state[r] != sim.REG_LINE or w.reg_buff[r] <= 0 or not w.reg_moving[r]
                or (float(w.reg_tx[r]), float(w.reg_ty[r])) != self.goal[r]):
            self._end_ghost(r)
            return
        w.reg_ghost[r] = True                                # aucun régiment ne les gêne en chemin
        if len(ids):
            w.reg_tx[r], w.reg_ty[r] = w._off_cliff(float(w.x[ids].mean()), float(w.y[ids].mean()))
            self.goal[r] = (float(w.reg_tx[r]), float(w.reg_ty[r]))

    def _end_ghost(self, r: int) -> None:
        self.prey.pop(r, None)
        self.goal.pop(r, None)
        self.w.reg_pass[r] = False

    # ------------------------------------------------------------------ IA
    def ai_aim(self, r: int, a) -> bool | tuple[float, float] | None:
        w = self.w
        cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
        if a.id == "designate":                              # le plus gros groupe pas encore marqué
            m = w.monsters_near(cx, cy, a.range)
            m = m[w.mark_t[m] <= 0]
            if len(m) < sim.AI_ABILITY_MIN:
                return False
            cell = (w.x[m] // a.radius).astype(np.int64) * 1000 + (w.y[m] // a.radius).astype(np.int64)
            at = m[cell == np.bincount(cell).argmax()]
            return float(w.x[at].mean()), float(w.y[at].mean())
        if a.id == "detonation":
            return len(self._marked_near(cx, cy, BLAST_REACH)) >= AI_BLAST
        if a.id == "precision":
            return len(self._marked_near(cx, cy, w.ks[SENTINEL, REACH])) >= AI_GHOST
        if a.id == "sap":
            s = self._allies(r, elves=False)
            return len(s) > 0 and float((w.hp[s] / w.ks[w.kind[s], HP]).mean()) < 0.75
        if a.id == "ghost_charge":                           # pas avec un moral entamé, ni en bouchant une brèche
            return bool(w.reg_cover[r] < 0 and w.reg_morale[r] >= 60 and not w.reg_moving[r]
                        and len(self._marked_near(cx, cy, AI_GHOST_R)) >= AI_GHOST)
        return None

    # ------------------------------------------------------------------ réseau
    def state(self) -> dict:
        w = self.w
        ids = np.flatnonzero((w.mark_t > 0) & w.alive)
        return {"marked": pack(ids)} if len(ids) else {}

    def info(self) -> dict:
        return {"elves": {"blast": BLAST_REACH}}
