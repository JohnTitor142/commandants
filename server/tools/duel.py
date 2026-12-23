"""Duels d'équilibrage (docs/PLAN.md § 4, niveau 1) : UN régiment contre un paquet de monstres d'un type, sur terrain
dégagé, sans IA, sans héros, sans le reste de l'armée. Quelques secondes de calcul par duel.

    python -m tools.duel                               # Royaume : ses 5 types x 7 monstres
    python -m tools.duel --faction nains --budget 200   # paquets plus gros (valeur en or des monstres)
    python -m tools.duel --faction all --reps 3         # toutes les factions, 3 tirages par duel
    python -m tools.duel --kinds sword,axe --monsters orc,troll --neutral   # stats « neutres » (sans PV x3,5…)

Chaque paquet de monstres vaut le même OR (--budget) : 120 or = 120 rats, 60 gobelins, 24 orcs, 8 trolls…, ce qui
compare les monstres à « valeur » égale (l'or reflète la menace voulue). Les monstres partent à 260 px devant le
régiment, déjà face à eux ; le QG est loin (1 300 px), sans bonus de moral. Le régiment n'utilise pas ses compétences.

Résultat d'un duel : V (tous les monstres tués), C (tous sauf quelques-uns, coincés hors de portée : défaut connu),
D (déroute), A (anéanti), T (temps écoulé), P (des volants sont passés : ils visent le QG).
Colonnes du CSV (data/duel/…csv) : temps, pertes (soldats et %), monstres tués, moral
final, or des monstres tués, or des soldats perdus, et le RENDEMENT = or tué / or perdu (plus haut = meilleur).
"""
from __future__ import annotations

import argparse
import csv
import math
import time
from pathlib import Path

import numpy as np

from app.content.squads import men_of
from app.content.units import REG_COST, UNITS
from app.sim import (
    CELL,
    FACTIONS,
    OWNERS,
    REG_EMPTY,
    REG_LINE,
    REG_ROUT,
    TICK_RATE,
    Settings,
    World,
)
from tools.diag import low_priority

IDS = {u.id: i for i, u in enumerate(UNITS)}
# Pas le chaman par défaut : un paquet de 30 chamans se soigne sans fin (une vraie vague en a 1 à 7)
DEFAULT_MONSTERS = ("rat", "goblin", "orc", "bat", "troll", "spitter")
GAP = 260.0              # px entre le 1er rang et le centre du paquet de monstres
MAX_TIME = 90.0          # s de jeu au plus par duel
PASSED = 400.0           # px derrière le régiment : un monstre qui va plus loin est « passé »
STUCK_TIME = 15.0        # s sans aucune mort : les derniers monstres (au plus STUCK_PART du paquet) sont « coincés »
STUCK_PART = 0.05


def clear_spot(w: World) -> tuple[float, float, float]:
    """Un endroit dégagé de la carte, loin du QG, face à la horde : (x, y, orientation)."""
    ang = w.map.angle(0.5)
    face = w.map.face(ang)
    c, s = math.cos(face), math.sin(face)
    for rad in range(1300, 4000, 100):
        cx, cy = w.map.at(ang, rad, 1.6)
        ok = True
        for d in range(-300, 601, 20):
            for lat in range(-320, 321, 20):
                x, y = cx + d * c - lat * s, cy + d * s + lat * c
                if not (0 < x < w.w and 0 < y < w.h) or w.blocked[int(x // CELL), int(y // CELL)]:
                    ok = False
                    break
            if not ok:
                break
        if ok:
            return cx, cy, face
    raise SystemExit("pas d'endroit dégagé sur cette carte")


def duel(kind: int, monster: int, count: int, seed: int, neutral: bool, map_id: str) -> dict:
    kw = dict(monster_hp=1.0, monster_dps=1.0, monster_speed=1.0, troop_speed=1.0) if neutral else {}
    w = World(Settings(monsters=0, waves=0, seed=seed, map=map_id, **kw))
    # Terrain vide : ni armée de départ, ni héros, ni IA (tous les commandants sont « tenus par un joueur »)
    w.alive[:] = False
    for r in np.flatnonzero(w.reg_state != REG_EMPTY):
        w._free_regiment(int(r))
    w.vacant = [[] for _ in range(OWNERS)]
    w.humans = {o: "duel" for o in range(OWNERS)}
    w.gold[:] = 0
    w.hero_respawn[:] = 1e9
    cx, cy, face = clear_spot(w)
    r = w._new_regiment(0, kind, cx, cy, face, state=REG_LINE)
    for s, k in enumerate(men_of(kind)):         # (une escouade a plusieurs types)
        w._spawn(0, k, *w._slot_pos(r, s), reg=r, slot=s)
    size = int(w.reg_cap[r])
    # Paquet de monstres : disque devant le régiment (densité ~ une horde tassée)
    rng = np.random.default_rng(seed)
    mx, my = cx + GAP * math.cos(face), cy + GAP * math.sin(face)
    rad = 14.0 * math.sqrt(count)
    a, d = rng.uniform(0, 2 * math.pi, count), rad * np.sqrt(rng.uniform(0, 1, count))
    for k in range(count):
        w._spawn(1, monster, mx + d[k] * math.cos(a[k]), my + d[k] * math.sin(a[k]))
    w.leaks = 0
    dt = 1 / TICK_RATE
    result, t = "T", MAX_TIME
    quiet, last = 0.0, (0, size)                 # temps sans aucune mort, (tués, soldats) au pas précédent
    for _ in range(int(MAX_TIME * TICK_RATE)):
        w.step(dt)
        mons = np.flatnonzero(w.alive & (w.team == 1))
        now = (w.kills, int((w.alive & (w.team == 0)).sum()))
        quiet = 0.0 if now != last else quiet + dt
        last = now
        if w.reg_state[r] == REG_ROUT:
            result = "D"
        elif w.reg_state[r] == REG_EMPTY or not (w.alive & (w.team == 0)).any():
            result = "A"
        elif not len(mons):
            result = "P" if w.leaks else "V"
        else:
            behind = -((w.x[mons] - cx) * math.cos(face) + (w.y[mons] - cy) * math.sin(face))
            if (behind > PASSED).all():          # il ne reste que des monstres partis vers le QG
                result = "P"
            elif quiet >= STUCK_TIME and len(mons) <= max(1, STUCK_PART * count):
                result = "C"                     # quelques monstres coincés contre la ligne, hors de portée
        if result != "T":
            t = w.tick / TICK_RATE
            break
    alive = int((w.alive & (w.team == 0) & (w.reg == r)).sum())
    lost = size - alive
    gold_killed = w.kills * UNITS[monster].gold     # (la zone des mages tue sans créditer d'or : on compte ici)
    gold_lost = lost * REG_COST[kind] / size
    return {"resultat": result, "temps_s": round(t, 1), "effectif": size, "pertes": lost,
            "pertes_pct": round(100 * lost / size), "monstres": count, "tues": int(w.kills),
            "moral": round(float(max(0.0, w.reg_morale[r])), 1) if w.reg_state[r] != REG_EMPTY else 0.0,
            "or_tue": round(gold_killed), "or_perdu": round(gold_lost),
            "rendement": round(gold_killed / gold_lost, 2) if gold_lost else None}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--faction", default="royaume", help=f"une faction, ou all ({', '.join(FACTIONS)})")
    p.add_argument("--kinds", default="", help="types de troupe (identifiants de units.py) au lieu d'une faction")
    p.add_argument("--monsters", default=",".join(DEFAULT_MONSTERS))
    p.add_argument("--budget", type=float, default=120, help="valeur en or de chaque paquet de monstres")
    p.add_argument("--reps", type=int, default=1, help="tirages par duel (moyenne)")
    p.add_argument("--neutral", action="store_true", help="monstres aux stats neutres (sans le réglage de difficulté)")
    p.add_argument("--map", default="classique")
    p.add_argument("--out", default="")
    a = p.parse_args()
    low_priority()

    if a.kinds:
        groups = {"choix": [IDS[k] for k in a.kinds.split(",")]}
    elif a.faction == "all":
        groups = {f: list(FACTIONS[f]["roster"]) for f in FACTIONS}
    else:
        groups = {a.faction: list(FACTIONS[a.faction]["roster"])}
    monsters = [IDS[m] for m in a.monsters.split(",")]
    out = Path(a.out) if a.out else Path("data/duel") / f"duel_{a.faction if not a.kinds else 'choix'}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = ["faction", "troupe", "monstre", "tirage", "resultat", "temps_s", "effectif", "pertes", "pertes_pct",
            "monstres", "tues", "moral", "or_tue", "or_perdu", "rendement"]
    t0 = time.perf_counter()
    print(f"Paquets de {a.budget:.0f} or de monstres ; {'stats neutres' if a.neutral else 'réglage de partie'} ; "
          f"{a.reps} tirage(s). Case : résultat, temps, pertes %, rendement (or tué / or perdu)\n")
    with open(out, "w", newline="", encoding="utf-8-sig") as fh:
        cw = csv.writer(fh, delimiter=";")
        cw.writerow(cols)
        for fac, kinds in groups.items():
            print(f"== {fac}")
            print(f"{'':<24}" + "".join(f"{UNITS[m].name[:20]:>21}" for m in monsters))
            for k in kinds:
                cells = []
                for m in monsters:
                    count = max(1, round(a.budget / max(UNITS[m].gold, 1e-9)))
                    runs = [duel(k, m, count, seed, a.neutral, a.map) for seed in range(1, a.reps + 1)]
                    for i, res in enumerate(runs):
                        cw.writerow([fac, UNITS[k].id, UNITS[m].id, i + 1, *(res[c] for c in cols[4:])])
                    fh.flush()
                    res = runs[0]
                    tag = "".join(sorted({x["resultat"] for x in runs}))
                    tm = np.mean([x["temps_s"] for x in runs])
                    pct = np.mean([x["pertes_pct"] for x in runs])
                    killed = sum(x["or_tue"] for x in runs)
                    spent = sum(x["or_perdu"] for x in runs)
                    rend = f"{killed / spent:.1f}" if spent else "inf"
                    cells.append(f"{tag} {tm:>3.0f}s {pct:>3.0f}% {rend:>5}")
                print(f"{UNITS[k].name[:23]:<24}" + "".join(f"{c:>21}" for c in cells))
            print()
    print(f"{time.perf_counter() - t0:.0f} s de calcul ; CSV : {out.resolve()}")


if __name__ == "__main__":
    main()
