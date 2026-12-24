"""Pilotes « bon joueur » : ce que vaut une faction bien jouée, à comparer à l'IA qui ne bouge presque pas.

    python -m tools.pilots --faction elfes --seed 1            # le siège testé est tenu par le pilote
    python -m tools.pilots --faction elfes --seed 1 --ai       # le même siège tenu par l'IA du jeu
    python -m tools.pilots --faction elfes --seed 1 --team     # quatre pilotes de la même faction, jusqu'à la défaite
    python -m tools.pilots --report                            # minimum (IA) et maximum (pilote) par faction

Un seul commandant change (siège 0) ; ses trois alliés sont toujours les mêmes IA (ALLIES). Le pilote garde l'IA du jeu
pour l'économie, les achats, les compétences et le héros, et ajoute ce qu'un bon joueur fait en plus : lire l'annonce de
la vague, ranger sa ligne, prêter des troupes au côté attaqué, retirer un régiment avant qu'il casse, reculer ses
tireurs, plus les gestes propres à sa faction (`Pilot.special`). Il a les limites d'un humain : une décision toutes les
REACT s, ORDERS ordres au plus chacune, et uniquement des ordres de déplacement qu'un joueur peut donner.

Tués du siège testé : ils PLAFONNENT quand la faction abat déjà tout ce qui se présente ; pour juger une faction forte,
comparer les durées avec --team.

Ce n'est PAS un humain : à lire comme un ordre de grandeur, à confronter au journal des vraies parties."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from app import sim
from app.content.factions import moderne as mod
from app.content.formations import extent
from app.content.units import FLY, KIND_SPREAD, REACH, SUPPORT, UNITS
from app.sim import FACTIONS, OWNERS, TICK_RATE, Settings, World

from .diag import low_priority

OUT = Path("data/pilots")
SEAT = 0
ALLIES = ("royaume",) * 3
SAME = 4                    # vague à laquelle on compare les tués du siège testé : la durée de la partie, elle, dépend
#                             surtout des alliés (le château tombe souvent par un autre côté)
REACT = 0.5                 # s entre deux décisions
ORDERS = 2                  # ordres au plus par décision
HURT, SHAKEN = 0.45, 35.0   # part de l'effectif, moral : en dessous, le régiment est retiré au château...
FRESH, CALM = 0.8, 85.0     # ... et il revient au front quand il a retrouvé les deux (ou après REST s)
REST = 25.0
REST_R = 330.0              # px du QG
KITE_NEAR, KITE_N, KITE_STEP, KITE_MAX = 75.0, 6, 110.0, 330.0


class Pilot:
    kite = True             # ses tireurs reculent quand la mêlée ennemie les atteint
    heavy: tuple = ()       # types trop longs à remettre en place pour reculer
    lend = 3                # régiments qu'il garde chez lui quand la vague attaque un autre côté

    def __init__(self, w: World, owner: int) -> None:
        self.w, self.o = w, owner
        self.away: dict[int, float] = {}         # régiments au repos : s depuis leur départ
        self.back: dict[int, tuple] = {}         # poste d'un tireur qui a reculé
        self.planned = -1                        # dernière vague préparée
        self.orders = self.left = 0
        r = self.army()
        self.radius = float(np.median(np.hypot(w.home_x[r] - w.bx, w.home_y[r] - w.by)))
        self.facing = w.map.angle((owner + 0.5) / OWNERS)

    # ------------------------------------------------------------------ outils
    def army(self) -> np.ndarray:
        """Ses régiments en ligne qui tiennent le front (ni héros, ni garnison d'un plateau, ni garde du QG)."""
        w = self.w
        far = np.hypot(w.home_x - w.bx, w.home_y - w.by) > sim.GUARD_R + 100
        return np.flatnonzero((w.reg_owner == self.o) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero & far
                              & (w.reg_alive > 0) & (w.reg_reserve != sim.POST_HIGH))

    def melee(self, r) -> np.ndarray:
        return self.w.ks[self.w.reg_kind[r], REACH] < 60

    def go(self, r: int, x: float, y: float, face: float, home: bool = False) -> bool:
        """Un ordre de marche, compté comme un clic du joueur."""
        w = self.w
        if self.left <= 0:
            return False
        w._send(r, float(np.clip(x, 60, w.w - 60)), float(np.clip(y, 60, w.h - 60)), face, int(w.reg_files[r]))
        if home:
            w._set_home([r])
        self.left -= 1
        self.orders += 1
        return True

    def close(self, r: int, radius: float) -> np.ndarray:
        w = self.w
        return self.foes[np.hypot(w.x[self.foes] - w.reg_cx[r], w.y[self.foes] - w.reg_cy[r]) < radius]

    # ------------------------------------------------------------------ boucle
    def step(self) -> None:
        w = self.w
        if w.tick % int(REACT * TICK_RATE):
            return
        self.left = ORDERS
        self.foes = np.flatnonzero(w.alive & (w.team == 1) & (w.ks[w.kind, FLY] == 0))
        alive = set(self.army().tolist())
        for d in (self.away, self.back):
            for r in [r for r in d if r not in alive]:
                if d is self.away and w.reg_state[r] != sim.REG_EMPTY and w.reg_owner[r] == self.o:
                    w.reg_away[r] = False
                del d[r]
        if w.phase == sim.PHASE_PAUSE:
            self.prepare()
        self.rest()
        if w.phase == sim.PHASE_WAVE:
            self.special()
            if self.kite:
                self.step_back()

    # ------------------------------------------------------------------ avant la vague
    def prepare(self) -> None:
        """Pendant la pause : sa ligne en deux rangs face à l'attaque annoncée ; attaque ailleurs = il en prête."""
        w = self.w
        if self.planned != w.wave:
            self.planned = w.wave
            f = w.focus_state()
            ang = self.facing if f is None else math.atan2(f["y"] - w.by, f["x"] - w.bx)
            mine = int(w.support.sector(w.bx + 1000 * math.cos(ang), w.by + 1000 * math.sin(ang))) == self.o
            regs = [int(r) for r in self.army() if r not in self.away and not w.reg_away[r]]
            regs.sort(key=lambda r: (not self.melee(r), -w.reg_alive[r] / w.reg_cap[r]))
            sent = [] if mine or f is None else self.sent(regs)
            stay = [r for r in regs if r not in sent]
            self.todo = [("line", r, p) for r, p in self.layout(stay, ang if mine else self.facing)]
            self.todo += [("help", r, ang) for r in sent]
        while self.todo and self.left > 0:
            what, r, p = self.todo.pop(0)
            if w.reg_state[r] != sim.REG_LINE or r in self.away:
                continue
            if what == "help":
                t = int(w.support.sector(w.bx + 1000 * math.cos(p), w.by + 1000 * math.sin(p)))
                w.support.near = np.zeros(0, dtype=np.int64)
                w.support.near_sector = np.zeros(0, dtype=np.int64)
                p = w.support._spot(r, t)
            if math.hypot(w.reg_tx[r] - p[0], w.reg_ty[r] - p[1]) > 12.0:
                self.go(r, *p, home=True)

    def sent(self, regs: list[int]) -> list[int]:
        """Qui part aider : moitié mêlée, moitié tireurs, sauf ceux qu'il garde chez lui."""
        n = max(0, min(len(regs) - self.lend, len(regs) // 2))
        front, back = [r for r in regs if self.melee(r)], [r for r in regs if not self.melee(r)]
        out = []
        while len(out) < n and (front or back):
            for side in (front, back):
                if side and len(out) < n:
                    out.append(side.pop(0))
        return out

    def layout(self, regs: list[int], ang: float) -> list[tuple[int, tuple]]:
        """Mêlée devant, armes alternées ; tireurs juste derrière (les plus longues portées au fond) ; écarts serrés."""
        w = self.w
        c, s = math.cos(ang), math.sin(ang)
        front = [r for r in regs if self.melee(r) and not SUPPORT[w.reg_kind[r]]]
        back = sorted((r for r in regs if r not in front), key=lambda r: w.ks[w.reg_kind[r], REACH])
        front = self.mix(front)[:5] + self.mix(front)[5:]
        rows = [front[i:i + 4] for i in range(0, len(front), 4)][:1]
        rows += [back[i:i + 4] for i in range(0, len(back), 4)]
        rows += [front[i:i + 4] for i in range(4, len(front), 4)]
        out, depth = [], 0.0
        for row in rows:
            size = [extent(int(w.reg_form[r]), int(w.reg_files[r]), int(w.reg_cap[r]),
                           sim.SPACING * float(KIND_SPREAD[w.reg_kind[r]])) for r in row]
            x = -(sum(z[0] for z in size) + 24.0 * (len(row) - 1)) / 2
            deep = max((z[1] for z in size), default=0.0)
            for r, z in zip(row, size, strict=True):
                side = x + z[0] / 2
                x += z[0] + 24.0
                rad = self.radius - depth - z[1] / 2
                px, py = w.bx + rad * c - side * s, w.by + rad * s + side * c
                if w.march_cost[int(np.clip(px, 0, w.w - 1) // sim.CELL), int(np.clip(py, 0, w.h - 1) // sim.CELL)]:
                    out.append((r, (px, py, ang)))
            depth += deep + 40.0
        return out

    def mix(self, regs: list[int]) -> list[int]:
        """Deux voisins d'armes différentes autant que possible."""
        by: dict[int, list[int]] = {}
        for r in regs:
            by.setdefault(int(self.w.reg_kind[r]), []).append(r)
        out: list[int] = []
        while by:
            last = int(self.w.reg_kind[out[-1]]) if out else -1
            k = max(by, key=lambda k: (k != last, len(by[k])))
            out.append(by[k].pop(0))
            if not by[k]:
                del by[k]
        return out

    # ------------------------------------------------------------------ pendant la vague
    def rest(self) -> None:
        """Retirer un régiment avant qu'il casse ; au château il reprend son moral et ses survivants, puis revient."""
        w = self.w
        for r in list(self.away):
            self.away[r] += REACT
            full, calm = w.reg_alive[r] / w.reg_cap[r], w.reg_morale[r]
            if not w.reg_moving[r] and not w.reg_todo[r] and full < FRESH and w.depot[self.o].any():
                w.refill(self.o, [r])
            ready = calm >= CALM and (full >= FRESH or self.away[r] > REST) and not w.reg_todo[r]
            if (ready or self.away[r] > 2 * REST) and self.go(r, w.home_x[r], w.home_y[r], w.home_face[r]):
                w.reg_away[r] = False
                del self.away[r]
        if w.phase != sim.PHASE_WAVE:
            return
        regs = self.army()
        for r in regs[np.argsort(w.reg_morale[regs])]:
            r = int(r)
            hurt = w.reg_morale[r] < SHAKEN or w.reg_alive[r] < HURT * w.reg_cap[r]
            if (not hurt or r in self.away or w.reg_away[r] or w.reg_waver[r] > 0 or not self.may_leave(r)
                    or len(self.away) >= max(1, len(regs) // 3)):
                continue
            a = math.atan2(w.reg_cy[r] - w.by, w.reg_cx[r] - w.bx)
            if self.go(r, w.bx + REST_R * math.cos(a), w.by + REST_R * math.sin(a), a):
                w.reg_away[r] = True
                w.reg_cover[r] = -1
                w.support.to[r] = -1
                self.away[r] = 0.0
                self.back.pop(r, None)

    def may_leave(self, r: int) -> bool:
        """Au château il serait aussi exposé : inutile de reculer quand l'ennemi y est déjà."""
        w = self.w
        d = np.hypot(w.x[self.foes] - w.bx, w.y[self.foes] - w.by)
        return not (d < REST_R + 100).any()

    def step_back(self) -> None:
        """Tireurs au contact : un pas en arrière, puis retour au poste dès que la voie est libre."""
        w = self.w
        for r in list(self.back):
            free = not w.reg_moving[r] and len(self.close(r, 260.0)) < KITE_N and r not in self.away
            if free and self.go(r, *self.back[r]):
                w.reg_away[r] = False
                del self.back[r]
        for r in self.army():
            r = int(r)
            if self.melee(r) or w.reg_moving[r] or r in self.away or w.reg_kind[r] in self.heavy:
                continue
            if w.reg_away[r] and r not in self.back:
                continue
            near = self.close(r, KITE_NEAR + 40.0)
            d = math.hypot(w.reg_cx[r] - w.bx, w.reg_cy[r] - w.by)
            if len(near) < KITE_N or d < KITE_MAX:
                continue
            a = math.atan2(float(w.y[near].mean()) - w.reg_cy[r], float(w.x[near].mean()) - w.reg_cx[r])
            h = math.atan2(w.by - w.reg_cy[r], w.bx - w.reg_cx[r])
            self.back.setdefault(r, (float(w.home_x[r]), float(w.home_y[r]), float(w.home_face[r])))
            if self.go(r, w.reg_cx[r] + KITE_STEP * math.cos(h), w.reg_cy[r] + KITE_STEP * math.sin(h), a):
                w.reg_away[r] = True

    def special(self) -> None:
        """Gestes propres à la faction."""


class Nains(Pilot):
    """Ne bouge jamais une ligne enracinée : ni recul des tireurs, ni retrait avant que ce soit grave."""
    kite = False

    def may_leave(self, r: int) -> bool:
        w = self.w
        return super().may_leave(r) and (w.reg_alive[r] < 0.3 * w.reg_cap[r] or w.reg_morale[r] < 20)


class Royaume(Pilot):
    """Ligne serrée d'armes différentes : `layout` donne les liens ; un régiment lié ne recule pas seul."""
    kite = False


class Elfes(Pilot):
    """Marquer, puis faire payer : compétences de tir gardées pour un groupe marqué (règle de l'IA), et les Cerfs
    chargent dès que le groupe marqué est assez gros, au lieu d'attendre qu'il les atteigne."""

    def special(self) -> None:
        w = self.w
        for r in self.army():
            r = int(r)
            if w.reg_kind[r] != sim.STAG or w.reg_away[r] or w.reg_moving[r] or w.reg_morale[r] < 60:
                continue
            m = np.flatnonzero((w.mark_t > 0) & w.alive & (w.team == 1))
            m = m[np.hypot(w.x[m] - w.reg_cx[r], w.y[m] - w.reg_cy[r]) < 450.0]
            if len(m) >= 8 and w.reg_cd[r, 0] <= 0:
                w.use_ability(self.o, [r], 0)
                return


class Moderne(Pilot):
    """Fait tourner ses escouades : plein dès qu'aucun ennemi n'est proche ou presque à sec ; achète des caisses.
    Mortiers et tireurs d'élite ne bougent que presque à sec : chaque déplacement leur coûte leur mise en place."""
    heavy = (sim.MORTAR, sim.SNIPER, sim.HMG)

    def special(self) -> None:
        w, rule = self.w, self.w.rules["moderne"]
        if rule.crates[self.o] < 10 and rule.coming[self.o] == 0 and w.gold[self.o] >= mod.DELIVERY_COST + 150:
            w.order_ammo(self.o)
        gone = int((rule.trip[self.army()] > 0).sum())
        for r in self.army():
            r = int(r)
            if self.left <= 0 or gone >= 3 or rule.trip[r] or r in self.away or r in self.back:
                continue
            g = w.reg_gauge[r]
            if g < 20 or (g < 60 and w.reg_kind[r] not in self.heavy and not len(self.close(r, 600.0))):
                gone += w.supply(self.o, [r])
                self.left -= 1
                self.orders += 1


PILOTS = {"nains": Nains, "royaume": Royaume, "elfes": Elfes, "moderne": Moderne}


def play(a: argparse.Namespace) -> None:
    low_priority()
    team = (a.faction,) * OWNERS if a.team else (a.faction, *ALLIES)
    w = World(Settings(monsters=a.monsters, seed=a.seed, waves=20, map=a.map, factions=team))
    crew = [] if a.ai else [PILOTS[a.faction](w, o) for o in (range(OWNERS) if a.team else (SEAT,))]
    for _ in range(int(a.seconds * TICK_RATE)):
        for pilot in crew:
            pilot.step()
        w.step(1 / TICK_RATE)
        if w.phase in ("won", "lost"):
            break
    g = w.scores.journal(w.phase if w.phase in ("won", "lost") else "stopped")
    left = np.bincount(w.kind[w.alive & (w.team == 0) & (w.reg >= 0) & (w.reg_owner[w.reg] == SEAT)],
                       minlength=len(UNITS))
    g |= {"mode": ("4 " if a.team else "") + ("ia" if a.ai else "pilote"), "faction": a.faction, "seed": a.seed, "left": left.tolist(),
          "orders": sum(p.orders for p in crew)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.faction}_{g['mode'].replace(' ', '')}_{a.seed}.json").write_text(json.dumps(g), encoding="utf-8")
    row = g["waves"][-1]["rows"][SEAT] if g["waves"] else {}
    print(f"{a.faction:<9} {g['mode']:<7} graine {a.seed} : {g['end']} vague {g['wave']} à {g['time']} s ; "
          f"{row.get('kills', 0):.0f} tués, {g['orders']} ordres", flush=True)


def report(folder: Path) -> None:
    rows: dict[tuple[str, str], list] = {}
    for p in sorted(folder.glob("*.json")):
        g = json.loads(p.read_text(encoding="utf-8"))
        if len(g["waves"]) < SAME:
            continue                                         # (partie trop courte pour comparer à vague égale)
        dmg = [sum(u[2] for u in o) for o in g["units"]]
        share = 100 * dmg[SEAT] / max(1, sum(dmg))
        rows.setdefault((g["faction"], g["mode"]), []).append((
            g["time"], g["wave"], share, g["waves"][SAME - 1]["rows"][SEAT]["kills"]))
    print(f"{'faction':<9} {'mode':<7} {'parties':>7} {'durée':>7} {'min-max':>12} {'vague':>6} "
          f"{'part des dégâts':>16} {f'tués vague {SAME}':>14}")
    for (f, m), v in sorted(rows.items()):
        t, wave, share, kills = (np.array(c, dtype=float) for c in zip(*v, strict=True))
        print(f"{f:<9} {m:<7} {len(v):>7} {t.mean():>6.0f}s {t.min():>6.0f}-{t.max():<5.0f} {wave.mean():>5.1f} "
              f"{share.mean():>15.0f}% {kills.mean():>14.0f}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--faction", default="royaume", choices=sorted(FACTIONS))
    p.add_argument("--ai", action="store_true", help="siège testé tenu par l'IA du jeu")
    p.add_argument("--team", action="store_true", help="les QUATRE sièges tiennent cette faction : jusqu'où va-t-elle ?")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--seconds", type=float, default=1500, help="durée de jeu au plus")
    p.add_argument("--monsters", type=int, default=4000)
    p.add_argument("--map", default="grand-carrefour")
    p.add_argument("--report", nargs="?", const=str(OUT), help="bilan des parties d'un dossier")
    a = p.parse_args()
    if a.report:
        report(Path(a.report))
    else:
        if not a.ai and a.faction not in PILOTS:
            p.error(f"pas encore de pilote pour {a.faction}")
        play(a)


if __name__ == "__main__":
    main()
