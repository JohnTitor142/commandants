"""Esquivable ou pas ? (docs/PLAN.md § 7 V2) : pour chaque attaque de zone d'un boss, un régiment seul subit l'attaque
sur terrain dégagé, sans monstres ni IA, selon trois conduites :

    reste      : il ne bouge pas (= ce que coûte une attaque qu'on ne voit pas ou qu'on veut encaisser)
    +défense   : il ne bouge pas mais lance sa compétence de défense (case 1) 1,5 s avant la chute
    esquive 0s : il part tout de suite dans la meilleure des 8 directions (distance 450 px) : le MEILLEUR cas
    esquive 1s : idem avec 1 s de réaction du joueur (lire l'avertissement, cliquer) : le cas RÉALISTE

Mesure : part des PV totaux du régiment perdue quand l'attaque est tombée (+ 0,5 s). Une attaque est « esquivable »
si l'esquive à 1 s ramène la perte sous 10 %, « pour la forme » si rester ne coûte déjà presque rien.

    python -m tools.bossdodge                     # toutes les attaques, vague 18, sword / knight / warden
    python -m tools.bossdodge --wave 40 --kinds sword,knight
"""
from __future__ import annotations

import argparse
import copy
import math

import numpy as np

from app.content.bossattacks import ATTACKS
from app.content.dragon import DRAGON
from app.content.units import UNITS
from app.sim import DPS, HP, OWNERS, PHASE_WAVE, REG_EMPTY, REG_LINE, TICK_RATE, WORM, Settings, World
from tools.diag import low_priority
from tools.duel import clear_spot

DT = 1.0 / TICK_RATE
DIRS = [(math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)) for a in range(8)]
RUN = 450.0                 # distance de l'ordre d'esquive
AFTER = 0.5                 # s mesurées après la chute


def setup(boss_kind: int, attack: int, kind: int, wave: int, neighbor: bool = False,
          gap: float | None = None) -> tuple[World, int, int]:
    w = World(Settings(monsters=0, waves=0, lobby=False))
    w.alive[:] = False
    for r in np.flatnonzero(w.reg_state != REG_EMPTY):
        w._free_regiment(int(r))
    w.vacant = [[] for _ in range(OWNERS)]
    w.humans = {o: "dodge" for o in range(OWNERS)}
    w.hero_respawn[:] = 1e9
    cx, cy, face = clear_spot(w)
    r = w._new_regiment(0, kind, cx, cy, face, state=REG_LINE)
    for s in range(int(w.reg_cap[r])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    if gap is None:                                        # assez près pour attaquer
        gap = min(380.0, 0.7 * (ATTACKS[boss_kind][attack].reach or 400.0))
    if neighbor:                                           # un régiment d'un AUTRE commandant, collé à gauche (170 px)
        nx, ny = cx - 170 * math.sin(face), cy + 170 * math.cos(face)
        n = w._new_regiment(1, kind, nx, ny, face, state=REG_LINE)
        for s in range(int(w.reg_cap[n])):
            w._spawn(0, kind, *w._slot_pos(n, s), reg=n, slot=s)
    boss = w._spawn(1, boss_kind, cx + gap * math.cos(face), cy + gap * math.sin(face))
    w.reg_alive[r] = w.reg_cap[r]
    if boss_kind == WORM:                                  # sous le régiment, ou dehors pour de bon
        state = w.worms._dive(boss)
        if ATTACKS[boss_kind][attack].burrow:
            men = np.flatnonzero(w.alive & (w.reg == r))
            w.x[boss], w.y[boss] = w.x[men].mean(), w.y[men].mean()
        else:
            w.worms._out(boss, state)
            state["t"] = 1e9
    if boss_kind == DRAGON:                                 # en vol ou posé, avec l'attaque voulue tout de suite
        w.dragons.step(0.0)
        k = w.dragons.list[0]
        if attack == 0:
            k.phase, k.t, k.cd = "air", 1e9, 0.0
        else:
            w.dragons._landed(k)
            k.t, k.cd = 1e9, 0.0
            face = face + math.pi * (attack == 2)           # coup de queue : le régiment est dans son dos
    w.face[boss] = face + math.pi                           # il fait face au régiment (Colosse)
    w.ks[boss_kind, DPS] = 0.0                              # on ne mesure QUE l'attaque de zone, pas la mêlée du boss
    w.phase, w.wave = PHASE_WAVE, wave
    w.boss_waves = {}
    w.boss_cd[boss], w.boss_n[boss] = 0.0, attack          # sa première attaque : celle qu'on veut mesurer
    w.fx_out.clear()
    return w, boss, r


def loss(w: World, r: int, size: int, kind: int) -> float:
    """Part des PV du régiment perdue (morts comptés pour leurs PV max)."""
    mx = float(w.ks[kind, HP])
    mine = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
    return 1.0 - float(w.hp[mine].clip(0).sum()) / (size * mx)


def run_case(boss_kind: int, attack: int, kind: int, wave: int, gap: float | None = None) -> dict:
    w, boss, r = setup(boss_kind, attack, kind, wave, gap=gap)
    size = int(w.reg_cap[r])
    w.step(DT)
    ann = next((f for f in w.fx_out if f.get("t") == "aoe"), None)
    if ann is None:
        return {"erreur": "pas d'annonce"}
    warn = float(ann["dur"])
    base = copy.deepcopy(w)

    def play(delay: float, d: tuple[float, float] | None) -> float:
        v = copy.deepcopy(base)
        steps = round((warn + AFTER) * TICK_RATE)
        for i in range(steps):
            if d is not None and i == round(delay * TICK_RATE):
                cx, cy = float(v.reg_cx[r]), float(v.reg_cy[r])
                tx, ty = cx + d[0] * RUN, cy + d[1] * RUN
                v.order_line(0, [r], tx, ty, tx, ty)
            v.step(DT)
        return loss(v, r, size, kind)

    def guarded() -> float:                     # immobile, défense lancée 1,5 s avant la chute
        v = copy.deepcopy(base)
        for i in range(round((warn + AFTER) * TICK_RATE)):
            if i == round((warn - 1.5) * TICK_RATE):
                v.use_ability(0, [r], 0)
            v.step(DT)
        return loss(v, r, size, kind)

    stay = play(0.0, None)
    best0 = min(play(0.0, d) for d in DIRS)
    best1 = min(play(1.0, d) for d in DIRS)
    return {"annonce_s": warn, "reste": stay, "esquive0": best0, "esquive1": best1, "garde": guarded()}


def run_mark(boss_kind: int, attack: int, kind: int, wave: int) -> dict:
    """Marque : deux régiments de commandants différents côte à côte ; la marque poursuit l'un d'eux. Mesure la perte du
    marqué et du voisin si (A) personne ne bouge, (B) le marqué s'éloigne du voisin après 1 s (il EMMÈNE la marque)."""
    w, boss, _ = setup(boss_kind, attack, kind, wave, neighbor=True)
    size = int(w.reg_cap[int(np.flatnonzero(w.reg_state != REG_EMPTY)[0])])
    w.step(DT)
    ann = next((f for f in w.fx_out if f.get("t") == "aoe"), None)
    if ann is None or not ann.get("mark"):
        return {"erreur": "pas de marque"}
    marked = w.aoes[0]["reg"]
    other = [int(r) for r in np.flatnonzero(w.reg_state != REG_EMPTY) if r != marked][0]
    away = (w.reg_cx[marked] - w.reg_cx[other], w.reg_cy[marked] - w.reg_cy[other])
    norm = math.hypot(*away) or 1.0
    away = (away[0] / norm, away[1] / norm)
    out = {"annonce_s": float(ann["dur"])}
    for name, leave in (("ensemble", False), ("marque_part", True)):
        v = copy.deepcopy(w)
        for i in range(round((float(ann["dur"]) + AFTER) * TICK_RATE)):
            if leave and i == TICK_RATE:
                tx, ty = float(v.reg_cx[marked]) + away[0] * RUN, float(v.reg_cy[marked]) + away[1] * RUN
                v.order_line(int(v.reg_owner[marked]), [marked], tx, ty, tx, ty)
            v.step(DT)
        out[name] = (loss(v, marked, size, kind), loss(v, other, size, kind))
    return out


def verdict(res: dict) -> str:
    if res["reste"] < 0.05:
        return "inoffensive"
    if res["esquive1"] < 0.10:
        return "esquivable"
    if res["esquive0"] < 0.10:
        return "limite (esquive parfaite seulement)"
    return "A ENCAISSER"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wave", type=int, default=18)
    ap.add_argument("--kinds", default="sword,knight,warden")
    ap.add_argument("--boss", default="", help="un seul boss (identifiant : colossus, sandworm…)")
    a = ap.parse_args()
    ids = {u.id: i for i, u in enumerate(UNITS)}
    kinds = [ids[k] for k in a.kinds.split(",")]
    low_priority()
    print(f"vague {a.wave} : part des PV du régiment perdue (reste / esquive tout de suite / après 1 s de réaction)")
    for boss_kind, attacks in ATTACKS.items():
        if a.boss and UNITS[boss_kind].id != a.boss:
            continue
        for i, atk in enumerate(attacks):
            for kind in kinds:
                if atk.chase > 0:
                    m = run_mark(boss_kind, i, kind, a.wave)
                    if "erreur" in m:
                        print(f"{atk.name:16s} {m['erreur']}")
                        continue
                    e, p = m["ensemble"], m["marque_part"]
                    print(f"{atk.name:16s} {UNITS[kind].id:8s} annonce {m['annonce_s']:.1f}s  MARQUE, voisin collé : "
                          f"marqué {e[0]:4.0%} voisin {e[1]:4.0%} | le marqué s'éloigne après 1 s : "
                          f"marqué {p[0]:4.0%} voisin {p[1]:4.0%}")
                    continue
                for label, gap in ((("", None), ("au contact", 40.0)) if atk.shape == "ring" else (("", None),)):
                    res = run_case(boss_kind, i, kind, a.wave, gap)
                    if "erreur" in res:
                        print(f"{atk.name:16s} {res['erreur']}")
                        continue
                    print(f"{atk.name:14s} {UNITS[kind].id:6s} {label:10s} annonce {res['annonce_s']:.1f}s  "
                          f"reste {res['reste']:4.0%}  +défense {res['garde']:4.0%}  esquive0 {res['esquive0']:4.0%}  "
                          f"esquive1 {res['esquive1']:4.0%}  -> {verdict(res)}")


if __name__ == "__main__":
    main()
