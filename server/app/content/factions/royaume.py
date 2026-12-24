"""Royaume : la LIGNE COMBINÉE (docs/FICHES_FACTIONS.md § 3).

Deux régiments royaux d'armes DIFFÉRENTES, bien alignés côte à côte ou l'un derrière l'autre, sont LIÉS (deux liens au
plus chacun, aussi entre commandants). Chacun reçoit le bonus de l'arme de l'autre (`GAINS`) ; une compétence lancée
donne la MOITIÉ de son effet aux voisins liés ; un voisin qui se débande ou meurt coûte RUPTURE de moral. S'éloigner sur
ordre ne coûte rien, et le bonus dure encore LINGER s.

`compute_links` est PURE et a un jumeau dans le client (client/src/factions/royaume.js linksOf : aperçu des liens
pendant le tracé d'un ordre) ; vecteurs communs : client/test/links.json (`python -m tests.test_royaume` les régénère).
"""
from __future__ import annotations

import math

import numpy as np

from ... import sim
from ..units import UNITS
from .base import FactionRules

# (sim.py charge ce fichier pendant son propre chargement : ses constantes n'existent pas encore ici)
_ID = {u.id: k for k, u in enumerate(UNITS)}
ARMS = SWORD, SPEAR, ARCHER, MAGE, KNIGHT, CLERIC = tuple(_ID[i] for i in (
    "sword", "spear", "archer", "mage", "knight", "cleric"))
MAX_LINKS = 2
SIDE_GAP = 64.0            # px : écart maximal entre les bords de deux régiments côte à côte
SIDE_SHIFT = 48.0          # px : décalage maximal de leurs premiers rangs vers l'avant ou l'arrière
BACK_GAP = 96.0            # px : du dernier rang de celui de devant au premier rang de celui de derrière
OVERLAP = 32.0             # px : recouvrement toléré (régiments qui se serrent)
LINK_ANGLE = 0.5           # rad : écart maximal d'orientation
LINGER = 4.0               # s : le bonus après s'être éloigné sur ordre
START_GAP = 20.0           # px entre deux régiments de l'armée de départ
RUPTURE = 10.0             # moral perdu quand un régiment lié se débande ou meurt

SPEAR_TAKEN, SWORD_MORALE, ARCHER_ATK, MAGE_COOL = 0.8, 0.7, 1.15, 0.75
CLERIC_HEAL = 0.01         # part des PV max rendue par seconde
PRAYER_HEAL = 0.20         # Prière : part des PV rendue à son régiment ; la moitié aux voisins liés
HEAL_TICKS = 10            # pas entre deux soins des Clercs
AI_PRAYER = 0.75           # l'IA prie quand son régiment ou un voisin est sous cette part de ses PV
# Ce que je gagne d'un voisin de cette arme (texte affiché par le client)
GAINS = {SPEAR: "dégâts reçus x 0,8", SWORD: "moral perdu x 0,7", ARCHER: "dégâts x 1,15",
         MAGE: "recharge des compétences x 0,75", KNIGHT: "plus de moral perdu de flanc ou de dos",
         CLERIC: "1 % des PV rendus par seconde"}


def link_gap(a: tuple, b: tuple) -> float | None:
    """Écart (px) entre deux régiments s'ils peuvent se lier, sinon None. a, b = (id, arme, x, y, orientation, largeur,
    profondeur) ; (x, y) = milieu du premier rang."""
    _, ka, ax, ay, fa, wa, da = a
    _, kb, bx, by, fb, wb, db = b
    if ka == kb or abs(math.atan2(math.sin(fa - fb), math.cos(fa - fb))) >= LINK_ANGLE:
        return None
    # repère commun : l'orientation moyenne, pour un résultat identique dans les deux sens
    c, s = math.cos(fa) + math.cos(fb), math.sin(fa) + math.sin(fb)
    n = math.hypot(c, s)
    c, s = c / n, s / n
    ahead = (bx - ax) * c + (by - ay) * s                 # > 0 : b est devant
    side = abs(-(bx - ax) * s + (by - ay) * c)
    beside = side - (wa + wb) / 2
    if abs(ahead) <= SIDE_SHIFT and -OVERLAP <= beside <= SIDE_GAP:
        return max(beside, 0.0)
    behind = abs(ahead) - (db if ahead > 0 else da)
    if side <= max(wa, wb) / 2 and abs(ahead) > SIDE_SHIFT / 2 and -OVERLAP <= behind <= BACK_GAP:
        return max(behind, 0.0)
    return None


def compute_links(regs: list[tuple], prev=()) -> list[tuple[int, int]]:
    """Liens [(a, b)] (a < b) entre ces régiments. Au plus MAX_LINKS chacun : les liens déjà là d'abord (ils ne sautent
    pas de l'un à l'autre), puis les plus proches ; et d'abord ceux qui apportent une arme nouvelle aux deux."""
    old = {tuple(p) for p in prev}
    found = []
    for i, a in enumerate(regs):
        for b in regs[i + 1:]:
            gap = link_gap(a, b)
            if gap is not None:
                p = (min(a[0], b[0]), max(a[0], b[0]))
                found.append((p not in old, round(gap, 3), p))
    found.sort()
    arm = {r[0]: r[1] for r in regs}
    has = {r[0]: [] for r in regs}
    out = []
    for fresh in (True, False):                           # une 2e fois la même arme n'apporte rien : en dernier
        for _, _, (a, b) in found:
            if (a, b) in out or len(has[a]) >= MAX_LINKS or len(has[b]) >= MAX_LINKS:
                continue
            if fresh and (arm[b] in has[a] or arm[a] in has[b]):
                continue
            has[a].append(arm[b])
            has[b].append(arm[a])
            out.append((a, b))
    return sorted(out)


class Royaume(FactionRules):
    id = "royaume"

    def __init__(self, world):
        super().__init__(world)
        self.links: list[tuple[int, int]] = []
        self.bonus = np.zeros((len(world.reg_state), len(ARMS)))     # s de bonus restantes, par arme voisine
        self.col = {k: i for i, k in enumerate(ARMS)}
        self.arm = np.isin(np.arange(len(UNITS)), ARMS)
        self.next = 0                                     # pas du prochain calcul des liens

    def new_regiment(self, r: int) -> None:
        self._break(r)                                    # l'ancien occupant de cette place a disparu
        self.bonus[r] = 0.0

    def start(self, owner: int, regs: range) -> None:
        """Ligne de départ déjà liée : sur une grande carte, où les régiments sont loin les uns des autres, ils se
        serrent deux par deux (armes différentes), avec les tireurs derrière chaque paire."""
        w = self.w
        front = [r for r in regs if w.ks[w.reg_kind[r], sim.REACH] < 60]
        back = [r for r in regs if r not in front]
        for i, (a, b) in enumerate(zip(front[::2], front[1::2], strict=False)):
            boxes = [self._box(r, float(w.reg_cx[r]), float(w.reg_cy[r]), float(w.reg_face[r]), int(w.reg_files[r]),
                               int(w.reg_cap[r])) for r in (a, b)]
            if w.reg_kind[a] == w.reg_kind[b] or link_gap(*boxes) is not None:
                continue
            x, y = (boxes[0][2] + boxes[1][2]) / 2, (boxes[0][3] + boxes[1][3]) / 2
            c, s = (math.cos(boxes[0][4]) + math.cos(boxes[1][4])), (math.sin(boxes[0][4]) + math.sin(boxes[1][4]))
            face = math.atan2(s, c)
            c, s = math.cos(face), math.sin(face)
            left = 1 if (boxes[0][2] - x) * -s + (boxes[0][3] - y) * c > 0 else -1       # chacun garde son côté
            off = [left * (boxes[0][5] + START_GAP) / 2, -left * (boxes[1][5] + START_GAP) / 2]
            spots = [(r, x - s * o, y + c * o) for r, o in zip((a, b), off, strict=True)]
            if i < len(back):                             # tireurs : derrière celui du milieu de la ligne
                j = 1 if i % 2 == 0 else 0
                d = boxes[j][6] + 3 * START_GAP
                spots.append((back[i], spots[j][1] - c * d, spots[j][2] - s * d))
            if all(self._open(r, px, py, face) for r, px, py in spots):
                for r, px, py in spots:
                    self._put(r, px, py, face)

    def _open(self, r: int, x: float, y: float, face: float) -> bool:
        """Toute l'emprise du régiment, posé là, est-elle sur un terrain praticable ?"""
        w = self.w
        _, _, _, _, _, width, depth = self._box(r, x, y, face, int(w.reg_files[r]), int(w.reg_cap[r]))
        a, b = np.meshgrid(np.linspace(-depth / 2, depth / 2, 5), np.linspace(-width / 2, width / 2, 9))
        px = x + a * math.cos(face) - b * math.sin(face)
        py = y + a * math.sin(face) + b * math.cos(face)
        if px.min() < 0 or py.min() < 0 or px.max() >= w.w or py.max() >= w.h:
            return False
        return not w.blocked[(px // sim.CELL).astype(int), (py // sim.CELL).astype(int)].any()

    def _put(self, r: int, x: float, y: float, face: float) -> None:
        w = self.w
        w.reg_cx[r] = w.reg_tx[r] = x
        w.reg_cy[r] = w.reg_ty[r] = y
        w.reg_face[r] = w.reg_tface[r] = face
        for u in np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r)):
            w.x[u], w.y[u] = w._slot_pos(r, int(w.slot[u]))
            w.face[u] = face

    def partners(self, r: int) -> list[int]:
        return [b if a == r else a for a, b in self.links if r in (a, b)]

    def _box(self, r: int, x: float, y: float, face: float, files: int, n: int) -> tuple:
        w = self.w
        width, depth, _ = sim.form_extent(int(w.reg_form[r]), files, n, float(w.reg_gap[r]))
        return r, int(w.reg_kind[r]), x, y, face, width, depth

    def boxes(self, live: np.ndarray) -> list[tuple]:
        w = self.w
        return [self._box(int(r), float(w.reg_cx[r]), float(w.reg_cy[r]), float(w.reg_face[r]), int(w.reg_files[r]),
                          int(w.reg_alive[r])) for r in np.flatnonzero(live)]

    def _live(self) -> np.ndarray:
        w = self.w
        kind = np.where(w.reg_mixed, 0, w.reg_kind)
        return (w.reg_state == sim.REG_LINE) & (w.reg_alive > 0) & ~w.reg_hero & ~w.reg_mixed & self.arm[kind]

    # ------------------------------------------------------------------ à chaque pas
    def update(self, dt: float) -> None:
        w = self.w
        live = self._live()
        if not live.any():
            if self.links:
                self.links = []
                self.bonus[:] = 0.0
            return
        for r in {r for p in self.links for r in p if not live[r]}:      # débandé ou anéanti
            self._break(r)
        if w.tick >= self.next:
            self.next = w.tick + sim.AI_EVERY
            self.links = compute_links(self.boxes(live), self.links)
        self.bonus = np.maximum(self.bonus - dt, 0.0)
        for a, b in self.links:
            self.bonus[a, self.col[int(w.reg_kind[b])]] = LINGER
            self.bonus[b, self.col[int(w.reg_kind[a])]] = LINGER
        self.bonus[~live] = 0.0
        on = self.bonus > 0
        if not on.any():
            return
        w.f_taken[on[:, self.col[SPEAR]]] *= SPEAR_TAKEN
        w.f_morale[on[:, self.col[SWORD]]] *= SWORD_MORALE
        w.f_atk[on[:, self.col[ARCHER]]] *= ARCHER_ATK
        w.f_cool[on[:, self.col[MAGE]]] *= MAGE_COOL
        w.f_flank[on[:, self.col[KNIGHT]]] = 0.0
        blessed = on[:, self.col[CLERIC]]
        if w.tick % HEAL_TICKS == 0 and blessed.any():
            men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg >= 0))
            men = men[blessed[w.reg[men]]]
            top = w.ks[w.kind[men], sim.HP]
            healed = w.hp[men] + CLERIC_HEAL * HEAL_TICKS / sim.TICK_RATE * top
            w.hp[men] = np.maximum(w.hp[men], np.minimum(top, healed))

    def _break(self, r: int) -> None:
        """RUPTURE : le régiment `r` s'est débandé ou n'existe plus ; ceux qui lui étaient liés perdent du moral et son
        bonus tout de suite."""
        lost = self.partners(r)
        if not lost:
            return
        w = self.w
        self.links = [p for p in self.links if r not in p]
        for p in lost:
            if w.reg_state[p] != sim.REG_LINE or w.reg_alive[p] == 0:
                continue
            w.reg_morale[p] -= RUPTURE
            w.reg_loss[p, 2] += RUPTURE                   # même cause affichée qu'une panique
            self.bonus[p] = 0.0                           # (les liens qui restent le remettent au même pas)
            w.emit_fx({"t": "rupture", "reg": p, "owner": int(w.reg_owner[p]), "lost": int(RUPTURE),
                       "x": round(float(w.reg_cx[p])), "y": round(float(w.reg_cy[p]))})

    # ------------------------------------------------------------------ compétences
    def cast(self, r: int, a) -> None:
        """Ordre partagé : les voisins liés reçoivent la moitié de l'effet."""
        if a.duration <= 0 or a.rule or not self.arm[self.w.reg_kind[r]]:
            return
        for p in self.partners(r):
            self.w.aid_reg(p, "order:" + a.id, a.duration, *(1.0 + (m - 1.0) / 2 for m in (a.atk, a.taken, a.speed)))

    def _health(self, r: int) -> float:
        """Part de leurs PV qui reste aux soldats VIVANTS du régiment."""
        w = self.w
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
        return float((w.hp[men] / w.ks[w.kind[men], sim.HP]).mean()) if len(men) else 1.0

    def ability(self, r: int, a, x: float | None, y: float | None) -> dict | str:
        """Prière : 20 % des PV rendus en 6 s à son régiment, 10 % à chaque voisin lié."""
        w = self.w
        crowd = [r, *self.partners(r)]
        if min(self._health(p) for p in crowd) > 0.99:
            return "personne n'est blessé"
        for p in crowd:
            rate = (PRAYER_HEAL if p == r else PRAYER_HEAL / 2) / a.duration
            w.reg_regen[p] = max(rate, float(w.reg_regen[p]) if w.reg_regen_t[p] > 0 else 0.0)
            w.reg_healer[p] = (w.reg_owner[r], w.reg_kind[r])
            w.reg_regen_t[p] = max(a.duration, float(w.reg_regen_t[p]))
        return {}

    # ------------------------------------------------------------------ IA
    def ai_aim(self, r: int, a) -> bool | None:
        return min(self._health(p) for p in (r, *self.partners(r))) < AI_PRAYER

    def ai_kind(self, owner: int, post: tuple, kind: int, options: list[int]) -> int:
        """Remplaçant d'un poste vacant : parmi les types débloqués, celui qui se lierait au plus d'armes voisines ; à
        égalité, le type prévu."""
        if not self.arm[kind]:
            return kind
        w = self.w
        others = [b for b in self.boxes(self._live()) if math.hypot(b[2] - post[0], b[3] - post[1]) < 400]

        def score(k: int) -> tuple:
            width, depth, _ = sim.form_extent(int(sim.KIND_FORM[k]), int(post[3]), int(sim.KIND_SIZE[k]),
                                              sim.SPACING * float(sim.KIND_SPREAD[k]))
            me = (len(w.reg_state), k, post[0], post[1], post[2], width, depth)
            arms = {b[1] for b in others if link_gap(me, b) is not None}
            return min(len(arms), MAX_LINKS), k == kind
        return max([k for k in options if self.arm[k]] or [kind], key=score)

    # ------------------------------------------------------------------ client
    def state(self) -> dict:
        """Liens [[a, b]…] et armes dont chaque régiment a le bonus {id: [types]} (4 s de plus que le lien)."""
        rows = np.flatnonzero((self.bonus > 0).any(axis=1))
        return {"links": [list(p) for p in self.links],
                "bonds": {int(r): [ARMS[i] for i in np.flatnonzero(self.bonus[r] > 0)] for r in rows}}

    def info(self) -> dict:
        return {"royaume": {"arms": list(ARMS), "gains": {int(k): v for k, v in GAINS.items()}, "max": MAX_LINKS,
                            "side_gap": SIDE_GAP, "side_shift": SIDE_SHIFT, "back_gap": BACK_GAP, "overlap": OVERLAP,
                            "angle": LINK_ANGLE, "rupture": RUPTURE}}
